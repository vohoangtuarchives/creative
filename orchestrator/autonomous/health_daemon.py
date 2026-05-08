"""
Health Daemon - Continuous system health monitoring.
Checks: API, disk, redis, n8n, nginx, pipelines.
"""
import os
import sys
import time
import shutil
import socket
import subprocess
import threading
import requests
import json
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import BASE_DIR, REDIS_HOST, REDIS_PORT

# Load .env file if exists
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    with open(_env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                if key not in os.environ:
                    os.environ[key] = val.strip('"\'')


class HealthCheck:
    """Base class for health checks."""
    def __init__(self, name: str, interval: int = 60):
        self.name = name
        self.interval = interval
        self.last_run: Optional[datetime] = None
        self.last_run_time: float = 0.0
        self.last_status = "unknown"
        self.last_error: Optional[str] = None
        self.history: list[dict] = []

    def check(self) -> bool:
        raise NotImplementedError

    def run(self) -> dict:
        try:
            self.last_run = datetime.now()
            self.last_run_time = time.time()
            result = self.check()
            self.last_status = "healthy" if result else "unhealthy"
            if not result and not self.last_error:
                self.last_error = "Check returned False"
            record = {
                "time": self.last_run.isoformat(),
                "status": self.last_status,
                "error": self.last_error,
            }
            self.history.append(record)
            self.history = self.history[-50:]
            return record
        except Exception as e:
            self.last_status = "error"
            self.last_error = str(e)
            record = {
                "time": datetime.now().isoformat(),
                "status": "error",
                "error": str(e),
            }
            self.history.append(record)
            self.history = self.history[-50:]
            return record


class APIHealthCheck(HealthCheck):
    """Check if LLM API is responsive."""
    def __init__(self, base_url: str, api_key: str = "", timeout: int = 10):
        super().__init__(name=f"api_{base_url.split('//')[-1].split('/')[0]}", interval=600)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def check(self) -> bool:
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
            if "kimi.com" in self.base_url:
                headers["User-Agent"] = "claude-code/0.1"
            resp = requests.get(
                f"{self.base_url}/models" if "/responses" not in self.base_url else self.base_url,
                headers=headers,
                timeout=self.timeout,
            )
            return resp.status_code < 500
        except requests.exceptions.Timeout:
            self.last_error = "Timeout"
            return False
        except requests.exceptions.ConnectionError:
            self.last_error = "Connection refused"
            return False
        except Exception as e:
            self.last_error = str(e)
            return False


class DiskHealthCheck(HealthCheck):
    """Check disk space."""
    def __init__(self, path: str = "/", min_free_gb: float = 5.0):
        super().__init__(name="disk", interval=300)
        self.path = path
        self.min_free_gb = min_free_gb

    def check(self) -> bool:
        usage = shutil.disk_usage(self.path)
        free_gb = usage.free / (1024**3)
        if free_gb < self.min_free_gb:
            self.last_error = f"Only {free_gb:.1f}GB free (min {self.min_free_gb}GB)"
            return False
        return True


class RedisHealthCheck(HealthCheck):
    """Check Redis connectivity."""
    def __init__(self, host: str = REDIS_HOST, port: int = REDIS_PORT):
        super().__init__(name="redis", interval=60)
        self.host = host
        self.port = port

    def check(self) -> bool:
        try:
            import redis as redis_lib
            r = redis_lib.Redis(host=self.host, port=self.port, socket_connect_timeout=3)
            return r.ping()
        except Exception as e:
            self.last_error = str(e)
            return False


class NginxHealthCheck(HealthCheck):
    """Check if site is accessible."""
    def __init__(self, url: str = "https://tuzy.vn", timeout: int = 10):
        super().__init__(name="nginx", interval=60)
        self.url = url
        self.timeout = timeout

    def check(self) -> bool:
        try:
            resp = requests.get(self.url, timeout=self.timeout)
            return resp.status_code == 200
        except Exception as e:
            self.last_error = str(e)
            return False


class N8nHealthCheck(HealthCheck):
    """Check n8n webhook health."""
    def __init__(self, url: str = "http://localhost:5678/healthz", timeout: int = 5):
        super().__init__(name="n8n", interval=120)
        self.url = url
        self.timeout = timeout

    def check(self) -> bool:
        try:
            resp = requests.get(self.url, timeout=self.timeout)
            return resp.status_code == 200
        except Exception as e:
            self.last_error = str(e)
            return False


class PipelineHealthCheck(HealthCheck):
    """Check if pipeline timers are active."""
    def __init__(self):
        super().__init__(name="pipeline_timers", interval=300)

    def check(self) -> bool:
        try:
            result = subprocess.run(
                ["systemctl", "list-timers", "--all"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            output = result.stdout
            # Check for our timers
            timers = ["creative-house-pipeline", "creative-house-novel", "creative-house-master"]
            missing = [t for t in timers if t not in output]
            if missing:
                self.last_error = f"Missing timers: {missing}"
                return False
            return True
        except Exception as e:
            self.last_error = str(e)
            return False


class HealthDaemon:
    """
    Continuous health monitoring daemon.
    Runs checks on intervals, triggers remediation on failure.
    """

    def __init__(self):
        self.checks: list[HealthCheck] = []
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.on_failure: Optional[Callable[[str, dict], None]] = None
        self.log_file = BASE_DIR / "logs" / "health_daemon.log"
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def add_check(self, check: HealthCheck):
        self.checks.append(check)

    def setup_default_checks(self):
        """Register all default health checks."""
        # NOTE: API health checks removed — only check APIs when actually using them.
        # Continuous polling of paid APIs wastes quota and annoys providers.

        self.add_check(DiskHealthCheck())
        self.add_check(RedisHealthCheck())
        self.add_check(NginxHealthCheck())
        self.add_check(N8nHealthCheck())
        self.add_check(PipelineHealthCheck())

    def _log(self, message: str):
        line = f"[{datetime.now().isoformat()}] {message}"
        print(line)
        with open(self.log_file, "a") as f:
            f.write(line + "\n")

    def _run_checks(self):
        """Run all checks and trigger remediation if needed."""
        any_api_was_unhealthy = False
        api_now_healthy = False

        for check in self.checks:
            result = check.run()
            if result["status"] != "healthy":
                self._log(f"UNHEALTHY: {check.name} - {result.get('error', 'unknown')}")
                if check.name.startswith("api_"):
                    any_api_was_unhealthy = True
                if self.on_failure:
                    try:
                        self.on_failure(check.name, result)
                    except Exception as e:
                        self._log(f"Remediation error for {check.name}: {e}")
            else:
                # Only log healthy periodically to avoid spam
                if len(check.history) == 1 or check.history[-2].get("status") != "healthy":
                    self._log(f"HEALTHY: {check.name}")
                if check.name.startswith("api_"):
                    api_now_healthy = True

        # Auto-resume pipelines if API recovered from unhealthy
        if api_now_healthy and any_api_was_unhealthy:
            self._try_resume_pipelines()

    def _try_resume_pipelines(self):
        """Auto-resume paused pipelines if APIs are healthy."""
        try:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from agent_cms.quality_gate import QualityGate
            gate = QualityGate()
            for pipeline in ["blog", "novel"]:
                state = gate.memory.get_pipeline_state(pipeline)
                if state.get("status") == "paused":
                    gate.resume_pipeline(pipeline)
                    self._log(f"AUTO-RESUME: Pipeline '{pipeline}' resumed after API recovery")
                    self._send_alert(f"✅ Pipeline '{pipeline}' auto-resumed — API đã phục hồi")
        except Exception as e:
            self._log(f"AUTO-RESUME error: {e}")

    def _send_alert(self, message: str):
        """Send alert to Discord if webhook available."""
        webhook_url = os.getenv("DISCORD_WEBHOOK_URL", "")
        if not webhook_url:
            return
        try:
            import requests
            requests.post(
                webhook_url,
                json={"content": message},
                timeout=10,
            )
        except Exception:
            pass

    def run_once(self):
        """Run all checks once."""
        self._run_checks()

    def run_loop(self):
        """Main daemon loop."""
        self._log("Health daemon started")
        while self.running:
            now = time.time()
            for check in self.checks:
                if now - check.last_run_time >= check.interval:
                    result = check.run()
                    if result["status"] != "healthy":
                        self._log(f"UNHEALTHY: {check.name} - {result.get('error', 'unknown')}")
                        if self.on_failure:
                            try:
                                self.on_failure(check.name, result)
                            except Exception as e:
                                self._log(f"Remediation error for {check.name}: {e}")
                    else:
                        if len(check.history) == 1 or check.history[-2].get("status") != "healthy":
                            self._log(f"HEALTHY: {check.name}")
            # Sleep with early wake on stop
            for _ in range(10):
                if not self.running:
                    break
                time.sleep(1)
        self._log("Health daemon stopped")

    def start(self, background: bool = True):
        """Start the daemon."""
        if self.running:
            return
        self.running = True
        if background:
            self.thread = threading.Thread(target=self.run_loop, daemon=True)
            self.thread.start()
        else:
            self.run_loop()

    def stop(self):
        """Stop the daemon."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)

    def report(self) -> dict:
        """Get full health report."""
        return {
            "daemon_running": self.running,
            "checks": {
                check.name: {
                    "status": check.last_status,
                    "last_run": check.last_run.isoformat() if check.last_run else None,
                    "last_error": check.last_error,
                    "history_count": len(check.history),
                }
                for check in self.checks
            },
        }


def main():
    """CLI entry point for health daemon."""
    daemon = HealthDaemon()
    daemon.setup_default_checks()

    # Import remediator for self-healing
    from .remediator import Remediator
    rem = Remediator()
    daemon.on_failure = rem.remediate

    daemon.start(background=False)


if __name__ == "__main__":
    main()
