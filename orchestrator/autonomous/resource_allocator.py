"""
Resource Allocation AI.
Optimizes API usage, model selection, and pipeline frequency based on quota and costs.
"""
import os
import sys
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

sys.path.insert(0, str(Path(__file__).parent.parent))

DB_PATH = DATA_DIR / 'resource_allocator.db'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Cost estimates (USD per 1K tokens)
MODEL_COSTS = {
    "gpt-5.5": {"input": 0.003, "output": 0.015},
    "gpt-4o": {"input": 0.0025, "output": 0.01},
    "kimi-for-coding": {"input": 0.001, "output": 0.003},
    "qwen2.5:3b": {"input": 0, "output": 0},  # Local = free
    "qwen2.5:14b": {"input": 0, "output": 0},  # Local = free
}

# Quota limits
DEFAULT_QUOTA = {
    "tokens_per_5h": 50_000_000,
    "requests_per_min": 10,
}


class ResourceDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS usage_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider TEXT,
                    model TEXT,
                    tokens_input INTEGER DEFAULT 0,
                    tokens_output INTEGER DEFAULT 0,
                    cost_estimate REAL DEFAULT 0,
                    purpose TEXT,  -- blog, novel, feature, etc.
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS quota_state (
                    id INTEGER PRIMARY KEY,
                    period_start TEXT,
                    tokens_used INTEGER DEFAULT 0,
                    requests_made INTEGER DEFAULT 0,
                    budget_spent REAL DEFAULT 0,
                    budget_limit REAL DEFAULT 50.0
                );

                CREATE TABLE IF NOT EXISTS allocation_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    decision TEXT,
                    reason TEXT,
                    context TEXT,  -- JSON
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
            """)
            # Init quota state if empty
            conn.execute(
                """INSERT OR IGNORE INTO quota_state (id, period_start)
                   VALUES (1, datetime('now'))"""
            )
            conn.commit()

    def log_usage(self, provider: str, model: str, tokens_in: int = 0,
                  tokens_out: int = 0, purpose: str = "general"):
        cost = self._estimate_cost(model, tokens_in, tokens_out)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO usage_log (provider, model, tokens_input, tokens_output, cost_estimate, purpose)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (provider, model, tokens_in, tokens_out, cost, purpose)
            )
            # Update quota state
            conn.execute(
                """UPDATE quota_state SET
                    tokens_used = tokens_used + ?,
                    budget_spent = budget_spent + ?
                   WHERE id = 1""",
                (tokens_in + tokens_out, cost)
            )
            conn.commit()

    def _estimate_cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        costs = MODEL_COSTS.get(model, {"input": 0.001, "output": 0.003})
        return (tokens_in / 1000 * costs["input"]) + (tokens_out / 1000 * costs["output"])

    def get_quota_state(self) -> dict:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM quota_state WHERE id = 1").fetchone()
            if row:
                cols = [c[1] for c in conn.execute("PRAGMA table_info(quota_state)").fetchall()]
                return dict(zip(cols, row))
            return {}

    def get_usage_summary(self, hours: int = 24) -> dict:
        """Get usage summary for last N hours."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT provider, model, SUM(tokens_input), SUM(tokens_output), SUM(cost_estimate), COUNT(*)
                   FROM usage_log
                   WHERE created_at > datetime('now', '-' || ? || ' hours')
                   GROUP BY provider, model""",
                (hours,)
            ).fetchall()
            return {
                f"{r[0]}/{r[1]}": {
                    "tokens_in": r[2] or 0,
                    "tokens_out": r[3] or 0,
                    "cost": round(r[4] or 0, 4),
                    "calls": r[5],
                }
                for r in rows
            }

    def log_decision(self, decision: str, reason: str, context: dict = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO allocation_decisions (decision, reason, context) VALUES (?, ?, ?)",
                (decision, reason, json.dumps(context) if context else None)
            )
            conn.commit()

    def reset_period(self):
        """Reset quota period."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """UPDATE quota_state SET
                    period_start = datetime('now'),
                    tokens_used = 0,
                    requests_made = 0,
                    budget_spent = 0
                   WHERE id = 1"""
            )
            conn.commit()


class ResourceAllocator:
    """
    AI resource allocator that decides:
    - Which model to use for each task
    - Whether to run a pipeline
    - Whether to enable/disable expensive features
    """

    def __init__(self):
        self.db = ResourceDB()
        self.quota = DEFAULT_QUOTA

    def select_model(self, task: str, quality_required: str = "high") -> dict:
        """
        Select optimal model for a task based on quota and budget.
        
        task: blog, novel, feature, debug
        quality_required: low, medium, high
        """
        state = self.db.get_quota_state()
        tokens_used = state.get("tokens_used", 0)
        budget_spent = state.get("budget_spent", 0)
        budget_limit = state.get("budget_limit", 50.0)
        token_limit = self.quota["tokens_per_5h"]

        # Budget is tight
        if budget_spent > budget_limit * 0.9:
            return self._cloudflare_fallback("Budget nearly exhausted")

        # Tokens are tight
        if tokens_used > token_limit * 0.9:
            return self._cloudflare_fallback("Token quota nearly exhausted")

        # Normal operation: select based on task
        if task == "blog":
            if quality_required == "high":
                return self._model_choice("primary", "gpt-5.5", "High quality blog content")
            else:
                return self._model_choice("fallback", "kimi-for-coding", "Standard blog, saving quota")

        elif task == "novel":
            if quality_required == "high":
                return self._model_choice("primary", "gpt-5.5", "Creative writing needs best model")
            else:
                return self._model_choice("secondary", "gpt-4o", "Novel draft, good enough")

        elif task == "feature":
            # Features can use cheaper models
            return self._model_choice("fallback", "kimi-for-coding", "Feature execution, cost-effective")

        elif task == "debug":
            return self._model_choice("fallback", "kimi-for-coding", "Debug/coding task")

        return self._model_choice("primary", "gpt-5.5", "Default")

    def _model_choice(self, provider: str, model: str, reason: str) -> dict:
        return {
            "provider": provider,
            "model": model,
            "reason": reason,
            "estimated_cost_per_1k": MODEL_COSTS.get(model, {}).get("output", 0.003),
        }

    def _cloudflare_fallback(self, reason: str) -> dict:
        return {
            "provider": "cloudflare",
            "model": "@cf/meta/llama-3-8b-instruct",
            "reason": f"{reason}. Switching to Cloudflare fallback.",
            "estimated_cost_per_1k": 0,
        }

    def should_run_pipeline(self, pipeline: str) -> dict:
        """
        Decide whether a pipeline should run now.
        Considers: quota, budget, time since last run, priority.
        """
        state = self.db.get_quota_state()
        budget_spent = state.get("budget_spent", 0)
        budget_limit = state.get("budget_limit", 50.0)

        # Critical budget
        if budget_spent > budget_limit:
            self.db.log_decision(
                "pause_pipeline",
                f"Budget exceeded: ${budget_spent:.2f} > ${budget_limit}",
                {"pipeline": pipeline}
            )
            return {"run": False, "reason": "Budget exceeded", "next_check": "1h"}

        # Check time-based rules
        now = datetime.now()
        if pipeline == "blog":
            # Blog can run up to 6x/day
            pass
        elif pipeline == "novel":
            # Novel up to 6x/day
            pass

        return {"run": True, "reason": "Within budget and quota"}

    def adjust_features(self, feature_flags: dict) -> dict:
        """
        Adjust feature flags based on resource constraints.
        Returns updated feature flags.
        """
        state = self.db.get_quota_state()
        budget_spent = state.get("budget_spent", 0)
        budget_limit = state.get("budget_limit", 50.0)
        ratio = budget_spent / budget_limit if budget_limit > 0 else 0

        adjusted = dict(feature_flags)
        changes = []

        if ratio > 0.8:
            # Disable expensive features
            expensive = ["visual_novel", "podcast", "youtube_shorts"]
            for feat in expensive:
                if adjusted.get(feat, False):
                    adjusted[feat] = False
                    changes.append(f"Disabled {feat} (budget {ratio*100:.0f}%)")

        if ratio > 0.95:
            # Disable more
            medium = ["interactive_fiction", "multi_modal"]
            for feat in medium:
                if adjusted.get(feat, False):
                    adjusted[feat] = False
                    changes.append(f"Disabled {feat} (budget critical)")

        if ratio < 0.5:
            # Can re-enable features
            for feat in ["visual_novel", "podcast", "youtube_shorts"]:
                if not adjusted.get(feat, False) and feat in feature_flags:
                    adjusted[feat] = True
                    changes.append(f"Re-enabled {feat} (budget healthy)")

        if changes:
            self.db.log_decision(
                "adjust_features",
                f"Budget ratio {ratio*100:.1f}%",
                {"changes": changes, "new_flags": adjusted}
            )

        return adjusted

    def get_report(self) -> dict:
        """Get full resource allocation report."""
        state = self.db.get_quota_state()
        usage_24h = self.db.get_usage_summary(24)
        usage_7d = self.db.get_usage_summary(24 * 7)

        budget_limit = state.get("budget_limit", 50.0)
        budget_spent = state.get("budget_spent", 0)
        token_limit = self.quota["tokens_per_5h"]
        tokens_used = state.get("tokens_used", 0)

        return {
            "quota_state": state,
            "budget": {
                "spent": round(budget_spent, 4),
                "limit": budget_limit,
                "remaining": round(budget_limit - budget_spent, 4),
                "percent": round(budget_spent / budget_limit * 100, 1) if budget_limit > 0 else 0,
            },
            "tokens": {
                "used": tokens_used,
                "limit": token_limit,
                "remaining": token_limit - tokens_used,
                "percent": round(tokens_used / token_limit * 100, 1) if token_limit > 0 else 0,
            },
            "usage_24h": usage_24h,
            "usage_7d": usage_7d,
        }


def get_allocator() -> ResourceAllocator:
    """Get configured resource allocator."""
    return ResourceAllocator()


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"

    alloc = ResourceAllocator()

    if cmd == "report":
        report = alloc.get_report()
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))

    elif cmd == "select":
        task = sys.argv[2] if len(sys.argv) > 2 else "blog"
        quality = sys.argv[3] if len(sys.argv) > 3 else "high"
        choice = alloc.select_model(task, quality)
        print(json.dumps(choice, indent=2, ensure_ascii=False))

    elif cmd == "should-run":
        pipeline = sys.argv[2] if len(sys.argv) > 2 else "blog"
        result = alloc.should_run_pipeline(pipeline)
        print(json.dumps(result, indent=2, ensure_ascii=False))

    elif cmd == "reset":
        alloc.db.reset_period()
        print("Quota period reset")