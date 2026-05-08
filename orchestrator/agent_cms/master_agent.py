#!/usr/bin/env python3
"""
MasterAgent - The "CEO" agent that plans the day's work.
Runs once daily, analyzes system state, and assigns tasks to worker agents.
"""
import json
import logging
from datetime import datetime, timedelta

from agent_cms.monitor import PipelineMonitor
from agent_cms.orchestrator import AgentOrchestrator
from agent_cms.decision_engine import AgentDecisionEngine
from agent_cms.shared_memory import SharedMemory

try:
    from autonomous.topic_selector import TopicSelector
    from autonomous.resource_allocator import ResourceAllocator
    _self_directed_available = True
except ImportError:
    _self_directed_available = False

logger = logging.getLogger("agent_cms.master")


class MasterAgent:
    """Plans daily content production based on system state."""

    def __init__(self):
        self.monitor = PipelineMonitor()
        self.orchestrator = AgentOrchestrator()
        self.decision = AgentDecisionEngine()
        self.memory = SharedMemory()

    def generate_daily_plan(self) -> dict:
        """Analyze system and generate today's work plan."""
        dashboard = self.monitor.dashboard()
        quotas = dashboard["quotas"]
        production = dashboard["production"]
        content = dashboard["content_totals"]
        health = self.orchestrator.health_report()

        # Check system health
        critical_conflicts = [c for c in health["conflicts"] if c.get("severity") == "critical"]
        if critical_conflicts:
            plan = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "status": "paused",
                "reason": f"Critical conflicts detected: {len(critical_conflicts)}",
                "tasks": [],
                "conflicts": critical_conflicts,
            }
            logger.warning(f"[MASTER] Pausing all work due to {len(critical_conflicts)} critical conflicts")
            return plan

        # Check quotas
        healthy_providers = [q for q in quotas if q["status"] == "healthy"]
        if not healthy_providers:
            plan = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "status": "paused",
                "reason": "All API quotas exhausted",
                "tasks": [],
                "quotas": {q["provider"]: q["status"] for q in quotas},
            }
            logger.warning("[MASTER] Pausing all work due to exhausted quotas")
            return plan

        # Build plan
        tasks = []
        total_estimated_tokens = 0

        # Decide blog tasks
        blog_items_today = self._calculate_blog_tasks(content, production, quotas)
        tasks.extend(blog_items_today)
        for t in blog_items_today:
            total_estimated_tokens += self.decision.estimate_tokens_needed("article_write", 1500)

        # Decide novel tasks
        novel_items_today = self._calculate_novel_tasks(content, production, quotas)
        tasks.extend(novel_items_today)
        for t in novel_items_today:
            total_estimated_tokens += self.decision.estimate_tokens_needed("chapter_write", 3500)

        # Check if we can afford all tasks
        available_tokens = min(q["remaining_tokens"] for q in healthy_providers)
        if total_estimated_tokens > available_tokens * 0.8:
            # Reduce tasks proportionally
            reduction_ratio = (available_tokens * 0.8) / max(total_estimated_tokens, 1)
            target_count = max(1, int(len(tasks) * reduction_ratio))
            tasks = tasks[:target_count]
            logger.info(f"[MASTER] Reduced tasks to {len(tasks)} due to token budget")

        # Prioritize tasks
        tasks.sort(key=lambda t: t["priority"])

        plan = {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "status": "active",
            "reason": "Normal operations",
            "total_tasks": len(tasks),
            "estimated_tokens": sum(self.decision.estimate_tokens_needed(
                "chapter_write" if t["pipeline"] == "novel" else "article_write",
                3500 if t["pipeline"] == "novel" else 1500
            ) for t in tasks),
            "available_tokens": available_tokens,
            "quotas": {q["provider"]: q["status"] for q in quotas},
            "tasks": tasks,
            "content_goals": {
                "target_articles": len([t for t in tasks if t["pipeline"] == "blog"]),
                "target_chapters": len([t for t in tasks if t["pipeline"] == "novel"]),
            },
        }

        return plan

    def _calculate_blog_tasks(self, content: dict, production: dict, quotas: list) -> list:
        """Calculate how many blog articles to write today with topic selection."""
        tasks = []
        articles_24h = production["blog"]["items_created"]

        # Check resource allocation
        if _self_directed_available:
            alloc = ResourceAllocator()
            should_run = alloc.should_run_pipeline("blog")
            if not should_run["run"]:
                logger.warning(f"[MASTER] Blog pipeline paused: {should_run['reason']}")
                return tasks
            # Get model recommendation
            model_choice = alloc.select_model("blog", "high")
            target = min(6, max(3, 6 - articles_24h))
        else:
            target = min(6, max(3, 6 - articles_24h))
            model_choice = None

        # Select topics using TopicSelector
        topic_selector = TopicSelector() if _self_directed_available else None

        for i in range(target):
            task = {
                "type": "write_article",
                "pipeline": "blog",
                "priority": i + 1,
                "estimated_duration_min": 20,
                "topic_source": "auto" if i < 2 else "cross_content",
            }

            if topic_selector and i == 0:
                # First task gets the best topic
                topic_info = topic_selector.select_topic(strategy="balanced")
                task["topic"] = topic_info["topic"]
                task["category"] = topic_info["category"]
                task["topic_source"] = "autonomous_selector"

            if model_choice:
                task["model"] = model_choice["model"]
                task["provider"] = model_choice["provider"]

            tasks.append(task)

        return tasks

    def _calculate_novel_tasks(self, content: dict, production: dict, quotas: list) -> list:
        """Calculate how many novel chapters to write today."""
        tasks = []
        chapters_24h = production["novel"]["items_created"]

        if _self_directed_available:
            alloc = ResourceAllocator()
            should_run = alloc.should_run_pipeline("novel")
            if not should_run["run"]:
                logger.warning(f"[MASTER] Novel pipeline paused: {should_run['reason']}")
                return tasks
            model_choice = alloc.select_model("novel", "high")
        else:
            model_choice = None

        # Goal: 2-4 chapters per day (batch mode writes 3 per run)
        target = min(4, max(2, 4 - chapters_24h))

        for i in range(target):
            task = {
                "type": "write_chapter",
                "pipeline": "novel",
                "priority": i + 10,  # Novel lower priority than blog
                "estimated_duration_min": 30,
                "batch_size": 1,
            }
            if model_choice:
                task["model"] = model_choice["model"]
                task["provider"] = model_choice["provider"]
            tasks.append(task)

        return tasks

    def publish_plan(self, plan: dict = None):
        """Publish plan to shared memory for all agents to read."""
        plan = plan or self.generate_daily_plan()
        self.memory.set("state", "daily_plan", plan, ttl=86400)
        self.memory.set("state", "last_plan_generated", datetime.now().isoformat(), ttl=86400)

        # Also enqueue tasks for worker agents
        for i, task in enumerate(plan.get("tasks", [])):
            queue_name = f"{task['pipeline']}_tasks"
            self.memory.enqueue(queue_name, {
                "task_id": f"{plan['date']}-{i:03d}",
                **task,
                "assigned_at": datetime.now().isoformat(),
                "status": "pending",
            })

        logger.info(f"[MASTER] Published daily plan: {plan['total_tasks']} tasks, status={plan['status']}")
        return plan

    def get_plan(self) -> dict:
        """Read current daily plan."""
        return self.memory.get("state", "daily_plan", default={
            "date": datetime.now().strftime("%Y-%m-%d"),
            "status": "unknown",
            "tasks": [],
        })

    def execute_next_task(self) -> dict:
        """Worker agents call this to get their next task."""
        # Try blog queue first
        for pipeline in ["blog", "novel"]:
            task = self.memory.dequeue(f"{pipeline}_tasks")
            if task:
                task["status"] = "in_progress"
                task["started_at"] = datetime.now().isoformat()
                logger.info(f"[MASTER] Assigned task: {task['type']} ({pipeline})")
                return task

        return None

    def complete_task(self, task_id: str, success: bool = True, result: dict = None):
        """Mark a task as completed."""
        logger.info(f"[MASTER] Task {task_id} completed: success={success}")
        # Update metrics
        self.memory.record_metric("tasks_completed", 1 if success else 0, {
            "task_id": task_id,
            "success": success,
        })

    def run(self) -> dict:
        """Main entry point: generate and publish daily plan."""
        logger.info("[MASTER] Generating daily plan...")
        plan = self.generate_daily_plan()
        self.publish_plan(plan)
        return plan
