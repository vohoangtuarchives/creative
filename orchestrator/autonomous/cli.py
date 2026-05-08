"""
CLI for autonomous system management.
Usage: python -m autonomous.cli [status|report|resume|reset-cb]
"""
import os
import sys
import json
from pathlib import Path

# Resolve repo root before any config-dependent paths
_BASE = Path(__file__).resolve().parent.parent.parent

# Load .env
_env_file = _BASE / ".env"
if _env_file.exists():
    with open(_env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                if key not in os.environ:
                    os.environ[key] = val.strip('"\'')

sys.path.insert(0, str(_BASE / "orchestrator"))
from autonomous.health_daemon import HealthDaemon
from autonomous.circuit_breaker import CircuitBreakerRegistry
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR


def cmd_status():
    daemon = HealthDaemon()
    daemon.setup_default_checks()
    daemon.run_once()
    report = daemon.report()
    print(json.dumps(report, indent=2, ensure_ascii=False))


def cmd_report():
    cb_report = CircuitBreakerRegistry.report_all()
    print("=== Circuit Breakers ===")
    print(json.dumps(cb_report, indent=2, ensure_ascii=False))


def cmd_resume(pipeline: str):
    try:
        sys.path.insert(0, str(BASE_DIR / "orchestrator"))
        from agent_cms.quality_gate import QualityGate
        gate = QualityGate()
        gate.resume_pipeline(pipeline)
        print(f"Pipeline '{pipeline}' resumed")
    except Exception as e:
        print(f"Error: {e}")


def cmd_reset_cb(name: str = ""):
    if name:
        CircuitBreakerRegistry.reset(name)
        print(f"Circuit breaker '{name}' reset")
    else:
        # Reset all
        for name in list(CircuitBreakerRegistry._breakers.keys()):
            CircuitBreakerRegistry.reset(name)
        print("All circuit breakers reset")


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m autonomous.cli [status|report|resume <pipeline>|reset-cb [name]]")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "status":
        cmd_status()
    elif cmd == "report":
        cmd_report()
    elif cmd == "resume" and len(sys.argv) >= 3:
        cmd_resume(sys.argv[2])
    elif cmd == "reset-cb":
        cmd_reset_cb(sys.argv[2] if len(sys.argv) >= 3 else "")
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()