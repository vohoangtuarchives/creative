#!/usr/bin/env python3
"""
Token Cost Tracker — Monitor API usage and estimated spend.
Stores per-call records in SQLite, provides daily/weekly reports.
"""
import sqlite3
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, List

from config import LOGS_DIR

# Estimated cost per 1K tokens (USD) — adjust as needed
_PROVIDER_RATES = {
    "primary": 0.015,      # cx/gpt-5.5 ~$15/M tokens
    "secondary": 0.012,    # cx/gpt-5.4 ~$12/M tokens
    "fallback": 0.010,     # kimi ~$10/M tokens
    "default": 0.015,
}

_DB_PATH = LOGS_DIR / "token_usage.db"


class TokenTracker:
    """Tracks LLM API token usage and estimated cost."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or _DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS api_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    provider TEXT NOT NULL,
                    pipeline TEXT,
                    content_type TEXT,
                    content_id TEXT,
                    prompt_tokens INTEGER,
                    response_tokens INTEGER,
                    total_tokens INTEGER,
                    estimated_cost REAL,
                    model TEXT,
                    status TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_calls_ts ON api_calls(timestamp)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_calls_provider ON api_calls(provider)
            """)
            conn.commit()

    def record(
        self,
        provider: str,
        prompt: str,
        response: str,
        pipeline: str = "unknown",
        content_type: str = "unknown",
        content_id: str = "",
        model: str = "",
        status: str = "success",
    ) -> Dict:
        """Record a single API call."""
        # Token estimation: Vietnamese averages ~2 chars/token.
        prompt_tokens = max(1, len(prompt) // 2)
        response_tokens = max(0, len(response) // 2)
        total_tokens = prompt_tokens + response_tokens

        rate = _PROVIDER_RATES.get(provider, _PROVIDER_RATES["default"])
        cost = (total_tokens / 1000) * rate

        record = {
            "timestamp": time.time(),
            "provider": provider,
            "pipeline": pipeline,
            "content_type": content_type,
            "content_id": content_id,
            "prompt_tokens": prompt_tokens,
            "response_tokens": response_tokens,
            "total_tokens": total_tokens,
            "estimated_cost": round(cost, 6),
            "model": model,
            "status": status,
        }

        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("""
                INSERT INTO api_calls
                (timestamp, provider, pipeline, content_type, content_id,
                 prompt_tokens, response_tokens, total_tokens, estimated_cost, model, status)
                VALUES
                (:timestamp, :provider, :pipeline, :content_type, :content_id,
                 :prompt_tokens, :response_tokens, :total_tokens, :estimated_cost, :model, :status)
            """, record)
            conn.commit()

        return record

    def report(self, days: int = 7) -> Dict:
        """Generate usage report for last N days."""
        since = time.time() - (days * 86400)

        with sqlite3.connect(str(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row

            # Summary
            row = conn.execute(
                """SELECT COUNT(*) as calls,
                          SUM(total_tokens) as tokens,
                          SUM(estimated_cost) as cost
                   FROM api_calls WHERE timestamp > ?""",
                (since,),
            ).fetchone()

            # By provider
            provider_rows = conn.execute(
                """SELECT provider,
                          COUNT(*) as calls,
                          SUM(total_tokens) as tokens,
                          SUM(estimated_cost) as cost
                   FROM api_calls WHERE timestamp > ?
                   GROUP BY provider ORDER BY cost DESC""",
                (since,),
            ).fetchall()

            # By pipeline
            pipeline_rows = conn.execute(
                """SELECT pipeline,
                          COUNT(*) as calls,
                          SUM(total_tokens) as tokens,
                          SUM(estimated_cost) as cost
                   FROM api_calls WHERE timestamp > ?
                   GROUP BY pipeline ORDER BY cost DESC""",
                (since,),
            ).fetchall()

            # Daily breakdown
            daily_rows = conn.execute(
                """SELECT date(datetime(timestamp, 'unixepoch')) as day,
                          COUNT(*) as calls,
                          SUM(total_tokens) as tokens,
                          SUM(estimated_cost) as cost
                   FROM api_calls WHERE timestamp > ?
                   GROUP BY day ORDER BY day DESC""",
                (since,),
            ).fetchall()

        return {
            "period_days": days,
            "since": datetime.fromtimestamp(since).isoformat(),
            "summary": dict(row) if row else {},
            "by_provider": [dict(r) for r in provider_rows],
            "by_pipeline": [dict(r) for r in pipeline_rows],
            "daily": [dict(r) for r in daily_rows],
        }

    def health_check(self) -> Dict:
        """Quick cost health check — alert if spending too fast."""
        since_24h = time.time() - 86400
        since_1h = time.time() - 3600

        with sqlite3.connect(str(self.db_path)) as conn:
            row_24h = conn.execute(
                "SELECT SUM(estimated_cost) FROM api_calls WHERE timestamp > ?",
                (since_24h,),
            ).fetchone()
            row_1h = conn.execute(
                "SELECT SUM(estimated_cost) FROM api_calls WHERE timestamp > ?",
                (since_1h,),
            ).fetchone()

        cost_24h = row_24h[0] or 0.0
        cost_1h = row_1h[0] or 0.0

        alerts = []
        if cost_24h > 5.0:
            alerts.append(f"Daily cost ${cost_24h:.2f} exceeds $5 threshold")
        if cost_1h > 1.0:
            alerts.append(f"Hourly cost ${cost_1h:.2f} exceeds $1 threshold")

        return {
            "cost_24h_usd": round(cost_24h, 4),
            "cost_1h_usd": round(cost_1h, 4),
            "alerts": alerts,
            "healthy": len(alerts) == 0,
        }


def main():
    """CLI: print report."""
    tracker = TokenTracker()
    report = tracker.report(days=7)
    health = tracker.health_check()

    print("=" * 50)
    print("TOKEN COST REPORT (last 7 days)")
    print("=" * 50)
    print(f"Total calls: {report['summary'].get('calls', 0)}")
    print(f"Total tokens: {report['summary'].get('tokens', 0):,}")
    print(f"Est. cost: ${report['summary'].get('cost', 0):.4f}")
    print()
    print("By Provider:")
    for p in report["by_provider"]:
        print(f"  {p['provider']}: {p['calls']} calls, {p['tokens']:,} tokens, ${p['cost']:.4f}")
    print()
    print("Daily Breakdown:")
    for d in report["daily"]:
        print(f"  {d['day']}: {d['calls']} calls, ${d['cost']:.4f}")
    print()
    print("Health Check:")
    print(f"  24h cost: ${health['cost_24h_usd']:.4f}")
    print(f"  1h cost: ${health['cost_1h_usd']:.4f}")
    if health["alerts"]:
        for a in health["alerts"]:
            print(f"  ⚠️ {a}")
    else:
        print("  ✅ Cost within budget")


if __name__ == "__main__":
    main()
