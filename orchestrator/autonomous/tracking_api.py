"""
Lightweight tracking API for A/B tests and analytics.
Runs as a separate service, proxied by nginx under /api/.
"""
import os
import sys
import json
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from fastapi import FastAPI, Request, Form
    from fastapi.responses import JSONResponse
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

from autonomous.ab_testing import ABTestDB
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

DB_PATH = DATA_DIR / 'tracking.db'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = None
if HAS_FASTAPI:
    app = FastAPI(title="Creative House Tracking API")

    @app.post("/api/ab-click")
    async def ab_click(
        test_id: int = Form(...),
        variant: str = Form(...),
        slug: str = Form(...),
        session_id: Optional[str] = Form(None),
    ):
        db = ABTestDB()
        db.record_click(test_id, variant, session_id)
        return {"status": "ok"}

    @app.post("/api/ab-impression")
    async def ab_impression(
        test_id: int = Form(...),
        variant: str = Form(...),
        session_id: Optional[str] = Form(None),
        user_agent: Optional[str] = Form(None),
        referrer: Optional[str] = Form(None),
        ip_hash: Optional[str] = Form(None),
    ):
        db = ABTestDB()
        db.record_impression(test_id, variant, session_id, user_agent, referrer, ip_hash)
        return {"status": "ok"}

    @app.get("/api/ab-stats")
    async def ab_stats(test_id: int):
        db = ABTestDB()
        stats = db.get_stats(test_id)
        return stats

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "time": datetime.now().isoformat()}

    @app.get("/api/autonomous-report")
    async def autonomous_report():
        """Full autonomous system report."""
        from autonomous.health_daemon import HealthDaemon
        from autonomous.circuit_breaker import CircuitBreakerRegistry
        from autonomous.prompt_evolution import PromptEvolutionDB
        from autonomous.feedback_loop import FeedbackLoopDB
        from autonomous.monetization import MonetizationAgent
        from autonomous.replication import ReplicationEngine

        health = HealthDaemon()
        health.setup_default_checks()

        report = {
            "time": datetime.now().isoformat(),
            "health": health.report(),
            "circuit_breakers": CircuitBreakerRegistry.report_all(),
        }

        try:
            pedb = PromptEvolutionDB()
            report["prompt_evolution"] = {
                "categories": ["blog_writer", "blog_editor", "novel_chapter", "title_generator"],
            }
        except Exception:
            pass

        try:
            fldb = FeedbackLoopDB()
            evaluations = fldb.get_evaluations(limit=5)
            report["feedback_loop"] = {
                "recent_evaluations": len(evaluations),
                "latest_score": evaluations[0]["overall_score"] if evaluations else None,
            }
        except Exception:
            pass

        try:
            mon = MonetizationAgent()
            report["monetization"] = mon.get_dashboard()
        except Exception:
            pass

        try:
            rep = ReplicationEngine()
            report["replication"] = rep.get_ecosystem_report()
        except Exception:
            pass

        return report


def run_server(host: str = "127.0.0.1", port: int = 8000):
    """Run the tracking API server."""
    if not HAS_FASTAPI:
        print("FastAPI not installed. Run: pip install fastapi uvicorn")
        sys.exit(1)
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()