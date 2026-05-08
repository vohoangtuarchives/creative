#!/usr/bin/env python3
"""
Master Autonomous Loop — The brain of Creative House.
Runs continuously, orchestrating all agents, self-healing, and self-improving.

Architecture:
    ┌─────────────────────────────────────────────┐
    │              MASTER LOOP                    │
    │  ┌─────────┐  ┌──────────┐  ┌──────────┐  │
    │  │ Health  │  │ Resource │  │ Scheduler│  │
    │  │ Daemon  │  │Allocator │  │          │  │
    │  └────┬────┘  └────┬─────┘  └────┬─────┘  │
    │       │            │             │        │
    │  ┌────┴────────────┴─────────────┴────┐  │
    │  │        DECISION ENGINE              │  │
    │  │  Run blog? Run novel? Evolve?      │  │
    │  └─────────────────────────────────────┘  │
    │                    │                       │
    │       ┌────────────┼────────────┐         │
    │  ┌────┴────┐  ┌───┴────┐  ┌───┴────┐    │
    │  │ Pipeline│  │ Prompt │  │Roadmap │    │
    │  │ Runner  │  │Evolution│  │ Agent  │    │
    │  └─────────┘  └────────┘  └────────┘    │
    └─────────────────────────────────────────────┘
"""
import os
import sys
import time
import json
import signal
import threading
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import BASE_DIR, CONTENT_DIR, LOGS_DIR
from features.manager import FeatureManager
from autonomous.smart_scheduler import SmartScheduler
from autonomous.token_tracker import TokenTracker
from autonomous.health_daemon import HealthDaemon
from autonomous.remediator import Remediator
from autonomous.circuit_breaker import CircuitBreakerRegistry

logger_name = "master_loop"


class AutonomousLogger:
    """Structured logger for autonomous decisions."""
    def __init__(self):
        self.log_dir = LOGS_DIR
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.autonomous_log = self.log_dir / "autonomous_decisions.log"
        self.error_log = self.log_dir / "autonomous_errors.log"

    def decision(self, agent: str, decision: str, reason: str, confidence: float = 1.0):
        line = json.dumps({
            "timestamp": datetime.now().isoformat(),
            "agent": agent,
            "decision": decision,
            "reason": reason,
            "confidence": confidence,
        }, ensure_ascii=False)
        print(f"[AUTO] {line}")
        with open(self.autonomous_log, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def error(self, agent: str, error: str):
        line = json.dumps({
            "timestamp": datetime.now().isoformat(),
            "agent": agent,
            "error": error,
        }, ensure_ascii=False)
        print(f"[AUTO-ERROR] {line}")
        with open(self.error_log, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def alert(self, message: str):
        """Send Discord alert if webhook configured."""
        webhook_url = os.getenv("DISCORD_WEBHOOK_URL", "")
        if not webhook_url:
            return
        try:
            import requests
            requests.post(webhook_url, json={"content": message}, timeout=10)
        except Exception:
            pass


class MasterAutonomousLoop:
    """
    Main autonomous loop that runs 24/7.
    Makes decisions about what to run, when, and how.
    """

    def __init__(self):
        self.running = True
        self.logger = AutonomousLogger()
        self.features = FeatureManager()
        self.scheduler = SmartScheduler()
        self.token_tracker = TokenTracker()
        self.health_daemon: Optional[HealthDaemon] = None
        self.worker_thread: Optional[threading.Thread] = None
        self.worker_running = True

        # Decision counters
        self.loop_count = 0
        self.last_prompt_evolution = datetime.min
        self.last_roadmap_run = datetime.min
        self.last_feature_adjustment = datetime.min

        # Graceful shutdown
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)

    def _signal_handler(self, signum, frame):
        print(f"\n[SIGNAL] Received {signum}, shutting down gracefully...")
        self.running = False
        self.worker_running = False

    # ── Subsystems ──
    def _start_health_daemon(self):
        """Start health monitoring in background."""
        self.health_daemon = HealthDaemon()
        self.health_daemon.setup_default_checks()
        rem = Remediator()
        self.health_daemon.on_failure = rem.remediate
        self.health_daemon.start(background=True)
        self.logger.decision("health_daemon", "started", "Background health monitoring active")

    def _start_worker(self):
        """Start background job processor."""
        def worker_loop():
            try:
                from autonomous.worker import Worker
                w = Worker()
                while self.worker_running:
                    processed = w.process_one()
                    if not processed:
                        time.sleep(5)
                    else:
                        time.sleep(1)
            except Exception as e:
                self.logger.error("worker", f"Worker crashed: {e}")
                self.logger.alert(f"⚠️ Worker crashed: {e}")

        self.worker_thread = threading.Thread(target=worker_loop, daemon=True)
        self.worker_thread.start()
        self.logger.decision("worker", "started", "Background job processor active")

    # ── Decision Engine ──
    def _should_run_blog(self) -> bool:
        """Decide if blog pipeline should run now."""
        # 1. Check scheduler
        if not self.scheduler.should_run("blog"):
            return False
        # 2. Check budget
        health = self.token_tracker.health_check()
        if not health["healthy"]:
            self.logger.decision("blog", "skipped", f"Budget alert: {health['alerts']}", confidence=0.9)
            return False
        # 3. Check circuit breaker for primary provider
        cb = CircuitBreakerRegistry.get("primary")
        if cb.state.value == "open":
            self.logger.decision("blog", "skipped", "Primary provider circuit OPEN", confidence=0.8)
            return False
        return True

    def _should_run_novel(self) -> bool:
        """Decide if novel pipeline should run now."""
        if not self.scheduler.should_run("novel"):
            return False
        health = self.token_tracker.health_check()
        if not health["healthy"]:
            self.logger.decision("novel", "skipped", f"Budget alert: {health['alerts']}", confidence=0.9)
            return False
        cb = CircuitBreakerRegistry.get("fallback")
        if cb.state.value == "open":
            self.logger.decision("novel", "skipped", "Fallback provider circuit OPEN", confidence=0.8)
            return False
        return True

    def _run_blog_pipeline(self):
        """Execute blog pipeline with full error handling."""
        self.logger.decision("blog", "started", "SmartScheduler approved, budget OK")
        try:
            from pipeline import CreativePipeline
            pipeline = CreativePipeline()
            article = pipeline.run()
            if article:
                self.logger.decision("blog", "completed", f"Published: {article.get('slug')}")
                # Record for prompt evolution fitness
                self._record_fitness("blog", article)
            else:
                self.logger.decision("blog", "empty", "Pipeline returned empty")
        except Exception as e:
            self.logger.error("blog", str(e))
            self.scheduler.record_error()
            # Auto-retry after 5 min if it's a transient error
            if "timeout" in str(e).lower() or "connection" in str(e).lower():
                self.logger.decision("blog", "retry_scheduled", "Transient error, will retry next loop")

    def _run_novel_pipeline(self):
        """Execute novel pipeline with full error handling."""
        self.logger.decision("novel", "started", "SmartScheduler approved, budget OK")
        try:
            from narrative.db import NarrativeDB
            from narrative.pipeline import MultiNovelOrchestrator
            from llm_client import MultiLLMClient, LLMWrapper
            from config import BASE_DIR

            novel_slug = os.getenv("AUTO_NOVEL_SLUG", "default")
            db = NarrativeDB()
            llm = MultiLLMClient()
            llms = {
                "primary": LLMWrapper(llm, "primary"),
                "kimi": LLMWrapper(llm, "fallback"),
                "deepseek": LLMWrapper(llm, "deepseek"),
                "minimax": LLMWrapper(llm, "minimax"),
            }
            orchestrator = MultiNovelOrchestrator(
                db=db,
                llms=llms,
                run_root=BASE_DIR / "narrative" / "runs",
            )

            # Ensure novel is registered (if not exists, create minimal record)
            novel = db.get_novel(novel_slug)
            if not novel:
                # Try to load from existing story bible
                bible_path = BASE_DIR / "content" / "novels" / novel_slug / "story_bible.json"
                if bible_path.exists():
                    import json
                    with open(bible_path, "r", encoding="utf-8") as f:
                        bible = json.load(f)
                    meta = bible.get("meta", {})
                    db.create_novel(
                        slug=novel_slug,
                        title=meta.get("title", novel_slug),
                        genre=meta.get("genre", []),
                        total_chapters=meta.get("total_chapters_planned", 30),
                    )
                else:
                    db.create_novel(novel_slug, novel_slug, ["viễn tưởng"], 30)

            orchestrator.add_novel(novel_slug, novel_slug, ["viễn tưởng"], 30)
            result = orchestrator.run_chapter(novel_slug)
            if result.get("status") == "published":
                self.logger.decision("novel", "completed", f"Ch.{result['chapter_number']}: {result['word_count']} words")
            elif result.get("status") == "rejected":
                self.logger.decision("novel", "rejected", f"Ch.{result['chapter_number']} failed critic")
            else:
                self.logger.decision("novel", "empty", "No chapter returned")
            db.close()
        except Exception as e:
            self.logger.error("novel", str(e))
            self.scheduler.record_error()

    def _record_fitness(self, pipeline: str, article: dict):
        """Record article quality for prompt evolution."""
        if not self.features.is_enabled("self_improving"):
            return
        try:
            from autonomous.prompt_evolution import PromptEvolution
            evo = PromptEvolution("blog_writer")
            score, metrics = evo.calculate_fitness(article)
            active = evo.db.get_active_prompt("blog_writer")
            if active:
                evo.db.record_fitness(active["prompt_hash"], score, article.get("slug"), metrics)
        except Exception as e:
            self.logger.error("fitness", str(e))

    def _run_prompt_evolution(self):
        """Run prompt evolution every 24 hours."""
        if not self.features.is_enabled("self_improving"):
            return
        if datetime.now() - self.last_prompt_evolution < timedelta(hours=24):
            return
        self.last_prompt_evolution = datetime.now()
        self.logger.decision("prompt_evolution", "started", "24h cycle")
        try:
            from autonomous.prompt_evolution import run_evolution_cycle
            results = run_evolution_cycle()
            for r in results:
                self.logger.decision("prompt_evolution", r["action"], f"{r['category']}: gen {r.get('generation', '?')}")
            self.logger.alert(f"🧬 Prompt evolution completed: {len(results)} categories processed")
        except Exception as e:
            self.logger.error("prompt_evolution", str(e))

    def _run_roadmap_agent(self):
        """Run roadmap agent once per day."""
        if datetime.now() - self.last_roadmap_run < timedelta(hours=24):
            return
        self.last_roadmap_run = datetime.now()
        self.logger.decision("roadmap_agent", "started", "Daily cycle")
        try:
            from autonomous.roadmap_agent import RoadmapAgent
            agent = RoadmapAgent()
            # Observe → Generate → Decide & Act
            obs = agent.observer.observe_all()
            ideas = agent.generate_ideas(obs)
            # Auto-implement low-effort ideas
            implemented = 0
            for idea in ideas:
                if idea.get("effort", 10) <= 3 and idea.get("impact", 0) >= 7:
                    try:
                        agent._auto_implement(idea)
                        implemented += 1
                    except Exception as e:
                        self.logger.error("roadmap_implement", f"{idea.get('title')}: {e}")
            self.logger.decision("roadmap_agent", "completed", f"{len(ideas)} ideas, {implemented} auto-implemented")
            if implemented > 0:
                self.logger.alert(f"🚀 Roadmap agent auto-implemented {implemented} features")
        except Exception as e:
            self.logger.error("roadmap_agent", str(e))

    def _adjust_features(self):
        """Adjust feature flags based on budget every 6 hours."""
        if datetime.now() - self.last_feature_adjustment < timedelta(hours=6):
            return
        self.last_feature_adjustment = datetime.now()
        try:
            from autonomous.resource_allocator import ResourceAllocator
            allocator = ResourceAllocator()
            current_flags = self.features.flags
            adjusted = allocator.adjust_features(current_flags)
            # Write back if changed
            if adjusted != current_flags:
                import yaml
                flags_path = BASE_DIR / "feature-flags.yml"
                with open(flags_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                data["features"] = adjusted
                with open(flags_path, "w", encoding="utf-8") as f:
                    yaml.dump(data, f, allow_unicode=True)
                self.features.reload()
                changes = [k for k in adjusted if adjusted.get(k) != current_flags.get(k)]
                self.logger.decision("resource_allocator", "features_adjusted", f"Changed: {changes}")
                self.logger.alert(f"⚙️ Features auto-adjusted: {changes}")
        except Exception as e:
            self.logger.error("resource_allocator", str(e))

    # ── Main Loop ──
    def run(self):
        """Main autonomous loop."""
        print("=" * 60)
        print("  CREATIVE HOUSE — AUTONOMOUS MODE ACTIVATED")
        print("=" * 60)
        print(f"[MASTER] PID: {os.getpid()}")
        print(f"[MASTER] Base dir: {BASE_DIR}")
        print(f"[MASTER] Features: {self.features.enabled_features()}")

        # Start background services
        self._start_health_daemon()
        self._start_worker()

        self.logger.alert("🤖 Creative House entered FULL AUTONOMOUS mode")

        while self.running:
            self.loop_count += 1
            loop_start = time.time()
            print(f"\n[MASTER] Loop #{self.loop_count} — {datetime.now().isoformat()}")

            try:
                # 1. Resource & feature adjustment
                self._adjust_features()

                # 2. Prompt evolution (daily)
                self._run_prompt_evolution()

                # 3. Roadmap agent (daily)
                self._run_roadmap_agent()

                # Blog pipeline temporarily disabled (novels focus)
                # if self._should_run_blog():
                #     threading.Thread(target=self._run_blog_pipeline, daemon=True).start()

                # 5. Novel pipeline decision (run in background to not block loop)
                if self._should_run_novel():
                    threading.Thread(target=self._run_novel_pipeline, daemon=True).start()

                # 6. Sleep until next cycle
                elapsed = time.time() - loop_start
                sleep_time = max(60, 300 - elapsed)  # Min 1 min, target 5 min cycle
                print(f"[MASTER] Sleep {sleep_time:.0f}s")
                for _ in range(int(sleep_time)):
                    if not self.running:
                        break
                    time.sleep(1)

            except Exception as e:
                error_trace = traceback.format_exc()
                self.logger.error("master_loop", f"{e}\n{error_trace}")
                self.logger.alert(f"🚨 Master loop error: {e}")
                # Emergency sleep — don't spin on repeated errors
                time.sleep(60)

        # Shutdown
        print("\n[MASTER] Shutting down...")
        if self.health_daemon:
            self.health_daemon.stop()
        self.worker_running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=10)
        self.logger.alert("🔴 Creative House autonomous mode stopped")
        print("[MASTER] Goodbye.")


def main():
    loop = MasterAutonomousLoop()
    loop.run()


if __name__ == "__main__":
    main()
