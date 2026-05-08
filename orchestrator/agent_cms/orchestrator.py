#!/usr/bin/env python3
"""
Agent Orchestrator - Coordinates multiple agents to prevent conflicts,
manage scheduling, and ensure orderly content production.
"""
import logging
from datetime import datetime, timedelta
from typing import Optional, Callable
from dataclasses import dataclass

from agent_cms.shared_memory import SharedMemory
from agent_cms.content_registry import ContentRegistry

logger = logging.getLogger("agent_cms.orchestrator")


@dataclass
class AgentCapability:
    """What an agent can do."""
    name: str
    can_write: bool = True
    can_edit: bool = False
    can_publish: bool = False
    content_types: list = None
    pipelines: list = None
    priority: int = 0  # Higher = more important


class AgentOrchestrator:
    """Central coordinator for all agents."""

    def __init__(self):
        self.memory = SharedMemory()
        self.registry = ContentRegistry()
        self.agents: dict[str, AgentCapability] = {}

    def register_agent(self, cap: AgentCapability):
        """Register an agent's capabilities."""
        self.agents[cap.name] = cap
        self.memory.set_context(cap.name, {
            "status": "idle",
            "registered_at": datetime.now().isoformat(),
            "capabilities": {
                "can_write": cap.can_write,
                "can_edit": cap.can_edit,
                "can_publish": cap.can_publish,
                "content_types": cap.content_types or [],
                "pipelines": cap.pipelines or [],
            }
        })
        logger.info(f"[ORCHESTRATOR] Agent registered: {cap.name}")

    # --- Lock Management ---
    def request_work_lock(self, agent_name: str, lock_type: str, ttl: int = 600) -> bool:
        """
        Request permission to work on something.
        lock_type: 'pipeline:blog' | 'pipeline:novel' | 'file:{path}' | 'api:{provider}'
        """
        cap = self.agents.get(agent_name)
        if not cap:
            logger.error(f"[ORCHESTRATOR] Unknown agent: {agent_name}")
            return False

        # Check if this agent is allowed to hold this lock
        if lock_type.startswith("pipeline:"):
            pipeline = lock_type.split(":", 1)[1]
            if pipeline not in (cap.pipelines or []):
                logger.warning(f"[ORCHESTRATOR] {agent_name} not authorized for pipeline '{pipeline}'")
                return False

        acquired = self.memory.acquire_lock(lock_type, agent_name, ttl=ttl)
        if acquired:
            self.memory.set_context(agent_name, {
                **self.memory.get_context(agent_name),
                "status": "working",
                "current_lock": lock_type,
                "lock_acquired_at": datetime.now().isoformat(),
            })
        return acquired

    def release_work_lock(self, agent_name: str, lock_type: str):
        released = self.memory.release_lock(lock_type, agent_name)
        if released:
            self.memory.set_context(agent_name, {
                **self.memory.get_context(agent_name),
                "status": "idle",
                "current_lock": None,
                "last_work": datetime.now().isoformat(),
            })
        return released

    # --- Scheduling ---
    def should_pipeline_run(self, pipeline_name: str, min_interval_minutes: int = 30) -> bool:
        """Check if enough time has passed since last run."""
        state = self.memory.get_pipeline_state(pipeline_name)
        last_run = state.get("last_run")

        if not last_run:
            return True

        last = datetime.fromisoformat(last_run)
        elapsed = (datetime.now() - last).total_seconds() / 60

        if elapsed < min_interval_minutes:
            logger.info(f"[ORCHESTRATOR] Pipeline '{pipeline_name}' ran {elapsed:.0f}m ago, waiting...")
            return False

        # Check if lock is held
        if self.memory.is_locked(f"pipeline:{pipeline_name}"):
            logger.info(f"[ORCHESTRATOR] Pipeline '{pipeline_name}' is currently locked")
            return False

        return True

    def record_pipeline_run(self, pipeline_name: str, success: bool = True, content_count: int = 0, error: str = None):
        """Record that a pipeline ran."""
        state = self.memory.get_pipeline_state(pipeline_name)
        state["last_run"] = datetime.now().isoformat()
        if success:
            state["last_success"] = datetime.now().isoformat()
            state["error_count"] = 0
            state["content_produced"] = state.get("content_produced", 0) + content_count
        else:
            state["error_count"] = state.get("error_count", 0) + 1
            state["last_error"] = error
        state["status"] = "idle"
        self.memory.set_pipeline_state(pipeline_name, state)

    # --- Conflict Detection ---
    def detect_conflicts(self) -> list[dict]:
        """Detect potential conflicts between agents."""
        conflicts = []
        contexts = self.memory.get_all_contexts()

        # Two agents holding same type of lock?
        # Check for agents working on same content
        working_agents = {
            name: ctx for name, ctx in contexts.items()
            if ctx.get("status") == "working"
        }

        if len(working_agents) > 1:
            locks = [ctx.get("current_lock") for ctx in working_agents.values()]
            for i, (a1, ctx1) in enumerate(working_agents.items()):
                for a2, ctx2 in list(working_agents.items())[i+1:]:
                    lock1 = ctx1.get("current_lock")
                    lock2 = ctx2.get("current_lock")
                    if lock1 and lock2 and lock1.split(":")[0] == lock2.split(":")[0]:
                        conflicts.append({
                            "type": "concurrent_same_resource",
                            "agents": [a1, a2],
                            "resource": lock1.split(":")[0],
                            "severity": "warning",
                        })

        # Check for pipeline that failed too many times
        for pipeline in ["blog", "novel"]:
            state = self.memory.get_pipeline_state(pipeline)
            if state.get("error_count", 0) >= 3:
                conflicts.append({
                    "type": "pipeline_degraded",
                    "pipeline": pipeline,
                    "error_count": state["error_count"],
                    "severity": "critical",
                })

        return conflicts

    # --- Work Assignment ---
    def get_available_work(self) -> list[dict]:
        """Get list of work items that need doing."""
        work_items = []

        # Check blog pipeline
        if self.should_pipeline_run("blog", min_interval_minutes=180):  # 3 hours
            pending_articles = self.registry.count(content_type="article", status="draft")
            work_items.append({
                "type": "pipeline_run",
                "pipeline": "blog",
                "priority": 2 if pending_articles == 0 else 1,
                "reason": f"{pending_articles} articles pending",
            })

        # Check novel pipeline
        if self.should_pipeline_run("novel", min_interval_minutes=240):  # 4 hours
            pending_chapters = self.registry.count(content_type="novel_chapter", status="draft")
            work_items.append({
                "type": "pipeline_run",
                "pipeline": "novel",
                "priority": 2,
                "reason": f"{pending_chapters} chapters pending",
            })

        # Check if any content is stuck in editing too long
        # This would require timestamp checking in registry

        return sorted(work_items, key=lambda x: x["priority"])

    def assign_work(self, agent_name: str) -> Optional[dict]:
        """Assign the highest priority work to an agent."""
        cap = self.agents.get(agent_name)
        if not cap:
            return None

        available = self.get_available_work()
        for work in available:
            pipeline = work.get("pipeline")
            if pipeline in (cap.pipelines or []):
                lock_name = f"pipeline:{pipeline}"
                if self.request_work_lock(agent_name, lock_name):
                    return work

        return None

    # --- Health Check ---
    def health_report(self) -> dict:
        """Generate system health report."""
        contexts = self.memory.get_all_contexts()
        blog_state = self.memory.get_pipeline_state("blog")
        novel_state = self.memory.get_pipeline_state("novel")

        return {
            "timestamp": datetime.now().isoformat(),
            "agents": {
                name: {
                    "status": ctx.get("status", "unknown"),
                    "current_lock": ctx.get("current_lock"),
                }
                for name, ctx in contexts.items()
            },
            "pipelines": {
                "blog": blog_state,
                "novel": novel_state,
            },
            "content_stats": {
                "total_articles": self.registry.count(content_type="article"),
                "published_articles": self.registry.count(content_type="article", status="published"),
                "total_chapters": self.registry.count(content_type="novel_chapter"),
                "published_chapters": self.registry.count(content_type="novel_chapter", status="published"),
            },
            "conflicts": self.detect_conflicts(),
            "quota": {
                "primary": self.memory.get_quota_status("primary"),
                "secondary": self.memory.get_quota_status("secondary"),
                "fallback": self.memory.get_quota_status("fallback"),
            }
        }
