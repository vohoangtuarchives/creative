#!/usr/bin/env python3
"""
Agent Decision Engine - Enables agents to make autonomous decisions
about what to work on next, based on system state and goals.
"""
import random
import logging
from datetime import datetime

from agent_cms.orchestrator import AgentOrchestrator
from agent_cms.monitor import PipelineMonitor

logger = logging.getLogger("agent_cms.decision")


class AgentDecisionEngine:
    """Helps agents decide what to do next."""

    def __init__(self):
        self.orchestrator = AgentOrchestrator()
        self.monitor = PipelineMonitor()

    def what_should_i_do(self, agent_name: str, agent_type: str = "writer") -> dict:
        """
        Ask the engine what this agent should do next.
        Returns a decision dict with action, priority, and reasoning.
        """
        # Get system state
        quotas = self.monitor.get_all_quotas()
        health = self.orchestrator.health_report()
        conflicts = health.get("conflicts", [])

        # Check for critical issues first
        critical = [c for c in conflicts if c.get("severity") == "critical"]
        if critical:
            return {
                "action": "wait",
                "reason": f"Critical system issues detected: {critical[0]['type']}",
                "priority": 0,
                "details": critical,
            }

        # Check quota
        healthy_quotas = [q for q in quotas if q["status"] == "healthy"]
        if not healthy_quotas:
            return {
                "action": "wait",
                "reason": "All API quotas exhausted or in warning state",
                "priority": 0,
                "details": {"quotas": quotas},
            }

        # Get work assignment from orchestrator
        work = self.orchestrator.assign_work(agent_name)
        if work:
            return {
                "action": work["type"],
                "pipeline": work.get("pipeline"),
                "reason": work["reason"],
                "priority": work["priority"],
                "details": work,
            }

        # If no work available, suggest maintenance or idle
        return {
            "action": "idle",
            "reason": "No work available at this time",
            "priority": 0,
            "details": {"next_check": "30 minutes"},
        }

    def should_write_blog_or_novel(self) -> str:
        """
        Decide whether the system should prioritize blog or novel.
        Considers: content balance, quota, recent performance.
        """
        blog_prod = self.monitor.get_production_rate("blog", hours=24)
        novel_prod = self.monitor.get_production_rate("novel", hours=24)

        blog_total = self.monitor.registry.count(content_type="article")
        novel_total = self.monitor.registry.count(content_type="novel_chapter")

        # If we have way more blog articles than novel chapters, prioritize novel
        if blog_total > novel_total * 3:
            return "novel"

        # If novel is producing more, switch to blog for variety
        if novel_prod["items_created"] > blog_prod["items_created"] * 2:
            return "blog"

        # Otherwise random weighted choice
        weights = {
            "blog": max(1, 5 - blog_prod["items_created"]),
            "novel": max(1, 5 - novel_prod["items_created"]),
        }
        return random.choices(list(weights.keys()), weights=list(weights.values()))[0]

    def estimate_tokens_needed(self, task_type: str, target_words: int = 3000) -> int:
        """Estimate API tokens needed for a task."""
        # Rough estimates
        estimates = {
            "article_write": target_words * 2 + 1000,
            "article_edit": target_words,
            "chapter_write": target_words * 2 + 2000,
            "chapter_edit": target_words,
            "world_build": 3000,
            "character_design": 4000,
            "plot_outline": 5000,
        }
        return estimates.get(task_type, target_words * 2)

    def can_afford(self, task_type: str, target_words: int = 3000) -> bool:
        """Check if we have enough quota for this task."""
        needed = self.estimate_tokens_needed(task_type, target_words)
        quotas = self.monitor.get_all_quotas()

        for q in quotas:
            if q["status"] == "healthy" and q["remaining_tokens"] > needed:
                return True
        return False
