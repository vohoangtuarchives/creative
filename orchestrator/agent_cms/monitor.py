#!/usr/bin/env python3
"""
Pipeline Monitor - Tracks API quotas, agent health, content metrics.
Provides real-time insights into system performance.
"""
import logging
from datetime import datetime, timedelta
from typing import List, Dict

from agent_cms.shared_memory import SharedMemory
from agent_cms.content_registry import ContentRegistry

logger = logging.getLogger("agent_cms.monitor")


class PipelineMonitor:
    """Monitors system health and performance."""

    def __init__(self):
        self.memory = SharedMemory()
        self.registry = ContentRegistry()

    # --- API Quota Monitoring ---
    def check_quota(self, provider: str, max_calls_per_5h: int = 10000, max_tokens_per_5h: int = 50_000_000) -> dict:
        """Check if we're approaching quota limits."""
        quota = self.memory.get_quota_status(provider)
        calls = quota.get("calls", 0)
        tokens = quota.get("tokens", 0)

        call_ratio = calls / max_calls_per_5h
        token_ratio = tokens / max_tokens_per_5h

        status = "healthy"
        if call_ratio > 0.9 or token_ratio > 0.9:
            status = "critical"
        elif call_ratio > 0.7 or token_ratio > 0.7:
            status = "warning"

        return {
            "provider": provider,
            "calls": calls,
            "tokens": tokens,
            "call_ratio": round(call_ratio, 3),
            "token_ratio": round(token_ratio, 3),
            "status": status,
            "remaining_calls": max_calls_per_5h - calls,
            "remaining_tokens": max_tokens_per_5h - tokens,
        }

    def get_all_quotas(self) -> List[dict]:
        return [
            self.check_quota("primary"),
            self.check_quota("secondary"),
            self.check_quota("fallback"),
        ]

    # --- Content Metrics ---
    def get_production_rate(self, pipeline: str, hours: int = 24) -> dict:
        """Calculate content production rate."""
        if pipeline == "blog":
            ctype = "article"
        elif pipeline == "novel":
            ctype = "novel_chapter"
        else:
            ctype = None

        items = self.registry.find(content_type=ctype, limit=1000)
        cutoff = datetime.now() - timedelta(hours=hours)

        recent = []
        total_words = 0
        for item in items:
            created = item.get("created_at")
            if created:
                dt = datetime.fromisoformat(created.replace("Z", "+00:00").replace(" ", "T"))
                if dt > cutoff:
                    recent.append(item)
                    total_words += item.get("word_count", 0)

        return {
            "pipeline": pipeline,
            "period_hours": hours,
            "items_created": len(recent),
            "total_words": total_words,
            "avg_words_per_item": round(total_words / len(recent), 0) if recent else 0,
            "items_per_hour": round(len(recent) / hours, 2),
        }

    # --- Agent Performance ---
    def get_agent_performance(self, agent_name: str, hours: int = 24) -> dict:
        """Analyze agent's recent performance."""
        actions = self.registry.get_agent_history(agent_name, limit=200)
        cutoff = datetime.now() - timedelta(hours=hours)

        recent_actions = []
        for action in actions:
            ts = action.get("created_at")
            if ts:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00").replace(" ", "T"))
                if dt > cutoff:
                    recent_actions.append(action)

        writes = sum(1 for a in recent_actions if a["action"] == "write")
        edits = sum(1 for a in recent_actions if a["action"] == "edit")
        publishes = sum(1 for a in recent_actions if a["action"] == "publish")
        errors = sum(1 for a in recent_actions if a["action"] == "error")

        return {
            "agent": agent_name,
            "period_hours": hours,
            "total_actions": len(recent_actions),
            "writes": writes,
            "edits": edits,
            "publishes": publishes,
            "errors": errors,
            "success_rate": round((writes + edits + publishes) / max(len(recent_actions), 1) * 100, 1),
        }

    # --- System Dashboard ---
    def dashboard(self) -> dict:
        """Full system dashboard."""
        return {
            "timestamp": datetime.now().isoformat(),
            "quotas": self.get_all_quotas(),
            "production": {
                "blog": self.get_production_rate("blog", hours=24),
                "novel": self.get_production_rate("novel", hours=24),
            },
            "content_totals": {
                "articles": self.registry.count(content_type="article"),
                "chapters": self.registry.count(content_type="novel_chapter"),
            },
            "recent_actions": self.registry.get_recent_actions(limit=20),
        }
