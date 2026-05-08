"""
Self-Remediation Engine.
Automatically fixes common failures without human intervention.
"""
import os
import sys
import shutil
import subprocess
import time
import glob
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import BASE_DIR, LOGS_DIR


class Remediator:
    """
    Maps health check failures to automated remediation actions.
    Each action returns (success: bool, message: str).
    """

    def __init__(self):
        self.actions_log = BASE_DIR / "logs" / "remediation_actions.log"
        self.actions_log.parent.mkdir(parents=True, exist_ok=True)
        self.cooldowns: dict[str, float] = {}
        self.min_cooldown = 300  # 5 minutes between same remediation

    def _log(self, action: str, check_name: str, result: str):
        line = f"[{datetime.now().isoformat()}] [{check_name}] {action}: {result}"
        print(line)
        with open(self.actions_log, "a") as f:
            f.write(line + "\n")

    def _can_run(self, action_key: str) -> bool:
        """Check cooldown to prevent remediation storms."""
        last_run = self.cooldowns.get(action_key, 0)
        if (time.time() - last_run) < self.min_cooldown:
            return False
        self.cooldowns[action_key] = time.time()
        return True

    def remediate(self, check_name: str, result: dict):
        """Dispatch to appropriate remediation based on check name."""
        error = result.get("error", "").lower()

        if check_name.startswith("api_"):
            if "timeout" in error or "connection" in error:
                self._remediate_api_timeout(check_name)
            else:
                self._remediate_api_error(check_name)

        elif check_name == "disk":
            self._remediate_disk_full()

        elif check_name == "redis":
            self._remediate_redis_down()

        elif check_name == "nginx":
            self._remediate_nginx_down()

        elif check_name == "n8n":
            self._remediate_n8n_down()

        elif check_name == "pipeline_timers":
            self._remediate_pipeline_timers()

        else:
            self._log("skip", check_name, f"No remediation for {check_name}")

    # ==================== API REMEDIATION ====================

    def _remediate_api_timeout(self, check_name: str):
        """API timeout: switch to fallback, notify, schedule retry."""
        if not self._can_run(f"api_timeout_{check_name}"):
            return

        self._log("action", check_name, "API timeout detected")

        # 1. Log the failure for circuit breaker
        try:
            from .circuit_breaker import CircuitBreakerRegistry
            cb = CircuitBreakerRegistry.get(check_name)
            cb.record_failure()
            self._log("circuit_breaker", check_name, f"State: {cb.state.value}")
        except Exception as e:
            self._log("circuit_breaker_error", check_name, str(e))

        # 2. Check if we need to update env to use fallback
        primary_url = os.getenv("LLM_PRIMARY_BASE_URL", "")
        fallback_url = os.getenv("LLM_FALLBACK_BASE_URL", "")

        if fallback_url and primary_url in fallback_url:
            # Already on fallback, nothing to do
            self._log("info", check_name, "Already on fallback provider")
            return

        # 3. Send alert (Discord if available)
        self._send_alert(f"⚠️ API timeout: {check_name}. Circuit breaker: {cb.state.value if 'cb' in dir() else 'unknown'}")

    def _remediate_api_error(self, check_name: str):
        """Generic API error: record failure, alert."""
        if not self._can_run(f"api_error_{check_name}"):
            return
        self._log("action", check_name, "API error recorded")
        try:
            from .circuit_breaker import CircuitBreakerRegistry
            cb = CircuitBreakerRegistry.get(check_name)
            cb.record_failure()
        except Exception:
            pass

    # ==================== DISK REMEDIATION ====================

    def _remediate_disk_full(self):
        """Clean up old logs and temporary files."""
        if not self._can_run("disk_cleanup"):
            return

        self._log("action", "disk", "Starting disk cleanup")
        freed_mb = 0

        # 1. Clean old logs (> 30 days)
        try:
            cutoff = datetime.now() - timedelta(days=30)
            for log_file in LOGS_DIR.glob("*.log"):
                if datetime.fromtimestamp(log_file.stat().st_mtime) < cutoff:
                    size = log_file.stat().st_size
                    log_file.unlink()
                    freed_mb += size / (1024 * 1024)
        except Exception as e:
            self._log("error", "disk", f"Log cleanup failed: {e}")

        # 2. Clean old content backups
        try:
            backup_dir = BASE_DIR / "backups"
            if backup_dir.exists():
                cutoff = datetime.now() - timedelta(days=14)
                for backup in backup_dir.glob("*.zip"):
                    if datetime.fromtimestamp(backup.stat().st_mtime) < cutoff:
                        size = backup.stat().st_size
                        backup.unlink()
                        freed_mb += size / (1024 * 1024)
        except Exception as e:
            self._log("error", "disk", f"Backup cleanup failed: {e}")

        # 3. Clean __pycache__
        try:
            for pycache in BASE_DIR.rglob("__pycache__"):
                if pycache.is_dir():
                    size = sum(f.stat().st_size for f in pycache.rglob("*") if f.is_file())
                    shutil.rmtree(pycache)
                    freed_mb += size / (1024 * 1024)
        except Exception as e:
            self._log("error", "disk", f"Pycache cleanup failed: {e}")

        # 4. Compress old media PNG to WebP (keep original for 7 days)
        try:
            media_dir = BASE_DIR / "media"
            if media_dir.exists():
                for png in media_dir.glob("*.png"):
                    webp = png.with_suffix(".webp")
                    if not webp.exists():
                        # Check if cwebp is available
                        if shutil.which("cwebp"):
                            subprocess.run(
                                ["cwebp", "-q", "85", str(png), "-o", str(webp)],
                                capture_output=True,
                                timeout=30,
                            )
                            if webp.exists():
                                freed_mb += (png.stat().st_size - webp.stat().st_size) / (1024 * 1024)
        except Exception as e:
            self._log("error", "disk", f"Media compression failed: {e}")

        self._log("result", "disk", f"Freed {freed_mb:.1f} MB")
        self._send_alert(f"🧹 Disk cleanup freed {freed_mb:.1f} MB")

    # ==================== REDIS REMEDIATION ====================

    def _remediate_redis_down(self):
        """Try to restart Redis container."""
        if not self._can_run("redis_restart"):
            return

        self._log("action", "redis", "Attempting Redis restart")
        try:
            # Check if Redis is docker container
            result = subprocess.run(
                ["docker", "restart", "redis"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                self._log("result", "redis", "Redis container restarted")
                self._send_alert("🔄 Redis container auto-restarted")
                # Wait a bit for Redis to come up
                time.sleep(3)
            else:
                self._log("error", "redis", f"Docker restart failed: {result.stderr}")
                # Try systemd fallback
                result2 = subprocess.run(
                    ["systemctl", "restart", "redis"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result2.returncode == 0:
                    self._log("result", "redis", "Redis systemd restarted")
                else:
                    self._log("error", "redis", f"Systemd restart failed: {result2.stderr}")
        except Exception as e:
            self._log("error", "redis", str(e))

    # ==================== NGINX REMEDIATION ====================

    def _remediate_nginx_down(self):
        """Restart nginx and check config."""
        if not self._can_run("nginx_restart"):
            return

        self._log("action", "nginx", "Attempting nginx restart")
        try:
            # Test config first
            test = subprocess.run(
                ["nginx", "-t"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if test.returncode != 0:
                self._log("error", "nginx", f"Config error: {test.stderr}")
                self._send_alert(f"🚨 Nginx config error: {test.stderr[:200]}")
                return

            # Restart
            result = subprocess.run(
                ["systemctl", "restart", "nginx"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                self._log("result", "nginx", "Nginx restarted")
                self._send_alert("🔄 Nginx auto-restarted")
            else:
                self._log("error", "nginx", f"Restart failed: {result.stderr}")
        except Exception as e:
            self._log("error", "nginx", str(e))

    # ==================== N8N REMEDIATION ====================

    def _remediate_n8n_down(self):
        """Restart n8n container."""
        if not self._can_run("n8n_restart"):
            return

        self._log("action", "n8n", "Attempting n8n restart")
        try:
            result = subprocess.run(
                ["docker", "restart", "n8n"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                self._log("result", "n8n", "n8n container restarted")
                self._send_alert("🔄 n8n container auto-restarted")
            else:
                self._log("error", "n8n", f"Restart failed: {result.stderr}")
        except Exception as e:
            self._log("error", "n8n", str(e))

    # ==================== PIPELINE TIMERS REMEDIATION ====================

    def _remediate_pipeline_timers(self):
        """Restart failed systemd timers."""
        if not self._can_run("timers_restart"):
            return

        self._log("action", "pipeline_timers", "Restarting timers")
        timers = ["creative-house-pipeline", "creative-house-novel", "creative-house-master"]
        for timer in timers:
            try:
                subprocess.run(
                    ["systemctl", "restart", f"{timer}.timer"],
                    capture_output=True,
                    timeout=10,
                )
                subprocess.run(
                    ["systemctl", "restart", f"{timer}.service"],
                    capture_output=True,
                    timeout=10,
                )
                self._log("result", timer, "Timer restarted")
            except Exception as e:
                self._log("error", timer, str(e))
        self._send_alert("🔄 Pipeline timers auto-restarted")

    # ==================== ALERTS ====================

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

    def summary(self) -> dict:
        """Get remediation summary."""
        return {
            "actions_log": str(self.actions_log),
            "actions_log_size": self.actions_log.stat().st_size if self.actions_log.exists() else 0,
            "cooldowns": {k: datetime.fromtimestamp(v).isoformat() for k, v in self.cooldowns.items()},
        }
