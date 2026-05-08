#!/usr/bin/env python3
"""
Auto-quality Gate - Monitors pipeline health and automatically pauses
degraded pipelines to prevent wasting API quota on failing systems.
"""
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict

from agent_cms.shared_memory import SharedMemory
from agent_cms.orchestrator import AgentOrchestrator

logger = logging.getLogger("agent_cms.quality_gate")

# Alert webhook URL (can be n8n webhook for notifications)
ALERT_WEBHOOK = "http://localhost:5678/webhook/creative-house-alert"


class QualityGate:
    """Monitors and controls pipeline quality."""

    def __init__(self, max_errors: int = 3, cooldown_minutes: int = 60):
        self.max_errors = max_errors
        self.cooldown_minutes = cooldown_minutes
        self.memory = SharedMemory()
        self.orchestrator = AgentOrchestrator()

    def check_pipeline(self, pipeline_name: str) -> dict:
        """Check if a pipeline should be allowed to run."""
        state = self.memory.get_pipeline_state(pipeline_name)
        error_count = state.get("error_count", 0)
        last_error = state.get("last_error")
        status = state.get("status", "idle")

        # Check if manually paused
        if status == "paused":
            paused_at = state.get("paused_at")
            if paused_at:
                paused_dt = datetime.fromisoformat(paused_at)
                elapsed = (datetime.now() - paused_dt).total_seconds() / 60
                if elapsed > self.cooldown_minutes:
                    # Auto-resume after cooldown
                    self.resume_pipeline(pipeline_name)
                    return {"allowed": True, "reason": "Cooldown period ended, auto-resumed"}
            return {"allowed": False, "reason": f"Pipeline manually paused: {state.get('pause_reason', 'unknown')}"}

        # Check error threshold
        if error_count >= self.max_errors:
            self.pause_pipeline(pipeline_name, reason=f"{error_count} consecutive errors")
            self.send_alert(
                level="critical",
                title=f"Pipeline '{pipeline_name}' auto-paused",
                message=f"Pipeline has failed {error_count} times consecutively. Auto-paused for {self.cooldown_minutes} minutes.",
                details={"error_count": error_count, "last_error": last_error},
            )
            return {
                "allowed": False,
                "reason": f"Auto-paused: {error_count} consecutive errors",
                "cooldown_until": self._get_cooldown_time(),
            }

        # Check if we're in cooldown period after previous pause
        paused_until = state.get("paused_until")
        if paused_until:
            until_dt = datetime.fromisoformat(paused_until)
            if datetime.now() < until_dt:
                remaining = (until_dt - datetime.now()).total_seconds() / 60
                return {
                    "allowed": False,
                    "reason": f"In cooldown period, {remaining:.0f} minutes remaining",
                }

        return {"allowed": True, "reason": "Healthy"}

    def pause_pipeline(self, pipeline_name: str, reason: str = "manual"):
        """Pause a pipeline."""
        state = self.memory.get_pipeline_state(pipeline_name)
        state["status"] = "paused"
        state["pause_reason"] = reason
        state["paused_at"] = datetime.now().isoformat()
        state["paused_until"] = (datetime.now() + timedelta(minutes=self.cooldown_minutes)).isoformat()
        self.memory.set_pipeline_state(pipeline_name, state)
        logger.warning(f"[QUALITY_GATE] Pipeline '{pipeline_name}' paused: {reason}")

    def resume_pipeline(self, pipeline_name: str):
        """Resume a paused pipeline."""
        state = self.memory.get_pipeline_state(pipeline_name)
        state["status"] = "idle"
        state["error_count"] = 0
        state.pop("pause_reason", None)
        state.pop("paused_at", None)
        state.pop("paused_until", None)
        self.memory.set_pipeline_state(pipeline_name, state)
        logger.info(f"[QUALITY_GATE] Pipeline '{pipeline_name}' resumed")

    def record_success(self, pipeline_name: str):
        """Record successful run, reset error count."""
        state = self.memory.get_pipeline_state(pipeline_name)
        state["error_count"] = 0
        state["status"] = "idle"
        self.memory.set_pipeline_state(pipeline_name, state)

    def _get_cooldown_time(self) -> str:
        return (datetime.now() + timedelta(minutes=self.cooldown_minutes)).isoformat()

    def send_alert(self, level: str, title: str, message: str, details: dict = None):
        """Send alert via webhook or log."""
        alert = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "title": title,
            "message": message,
            "details": details or {},
        }

        # Store in shared memory for dashboard
        alerts = self.memory.get("state", "alerts", default=[])
        alerts.append(alert)
        alerts = alerts[-50:]  # Keep last 50
        self.memory.set("state", "alerts", alerts, ttl=604800)

        # Try webhook
        try:
            import requests
            requests.post(
                ALERT_WEBHOOK,
                json=alert,
                timeout=10,
                headers={"Content-Type": "application/json"},
            )
        except Exception:
            pass  # Webhook is optional

        # Always log
        if level == "critical":
            logger.critical(f"[ALERT] {title}: {message}")
        elif level == "warning":
            logger.warning(f"[ALERT] {title}: {message}")
        else:
            logger.info(f"[ALERT] {title}: {message}")

    def get_alerts(self, limit: int = 20) -> List[dict]:
        """Get recent alerts."""
        return self.memory.get("state", "alerts", default=[])[-limit:]

    def system_check(self) -> dict:
        """Run full system quality check."""
        results = {}
        for pipeline in ["blog", "novel"]:
            results[pipeline] = self.check_pipeline(pipeline)

        # Also check for any agents stuck in "working" state too long
        contexts = self.memory.get_all_contexts()
        stuck_agents = []
        for agent, ctx in contexts.items():
            if ctx.get("status") == "working":
                lock_time = ctx.get("lock_acquired_at")
                if lock_time:
                    elapsed = (datetime.now() - datetime.fromisoformat(lock_time)).total_seconds() / 60
                    if elapsed > 30:  # 30 minutes is too long
                        stuck_agents.append({"agent": agent, "lock": ctx.get("current_lock"), "minutes": elapsed})

        if stuck_agents:
            self.send_alert(
                level="warning",
                title="Agents stuck in working state",
                message=f"{len(stuck_agents)} agents have been working for >30 minutes",
                details={"stuck_agents": stuck_agents},
            )

        return {
            "timestamp": datetime.now().isoformat(),
            "pipelines": results,
            "stuck_agents": stuck_agents,
            "alerts_count": len(self.get_alerts()),
        }
