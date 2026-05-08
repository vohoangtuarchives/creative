#!/usr/bin/env python3
"""
Job Queue — SQLite-based async task queue for background processing.
Jobs: internal_link, social_queue, seo_optimize, bilingual_translate
"""
import sqlite3
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

_DB_PATH = LOGS_DIR / 'job_queue.db'


class JobQueue:
    """Simple SQLite job queue."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or _DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    created_at REAL,
                    started_at REAL,
                    finished_at REAL,
                    error TEXT,
                    retries INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)
            """)
            conn.commit()

    def enqueue(self, job_type: str, payload: dict) -> int:
        """Add a job to the queue."""
        with sqlite3.connect(str(self.db_path)) as conn:
            cur = conn.execute(
                "INSERT INTO jobs (job_type, payload, status, created_at) VALUES (?, ?, 'pending', ?)",
                (job_type, json.dumps(payload, ensure_ascii=False), time.time()),
            )
            conn.commit()
            return cur.lastrowid

    def dequeue(self, job_types: Optional[List[str]] = None) -> Optional[Dict]:
        """Get next pending job."""
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM jobs WHERE status = 'pending'"
            params = []
            if job_types:
                placeholders = ','.join('?' for _ in job_types)
                query += f" AND job_type IN ({placeholders})"
                params.extend(job_types)
            query += " ORDER BY created_at LIMIT 1"

            row = conn.execute(query, params).fetchone()
            if not row:
                return None

            job = dict(row)
            job["payload"] = json.loads(job["payload"])

            # Mark as running
            conn.execute(
                "UPDATE jobs SET status = 'running', started_at = ? WHERE id = ?",
                (time.time(), job["id"]),
            )
            conn.commit()
            return job

    def complete(self, job_id: int, success: bool = True, error: str = ""):
        """Mark job as completed or failed."""
        status = "completed" if success else "failed"
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute(
                "UPDATE jobs SET status = ?, finished_at = ?, error = ? WHERE id = ?",
                (status, time.time(), error, job_id),
            )
            conn.commit()

    def retry(self, job_id: int):
        """Increment retry count and re-queue."""
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute(
                "UPDATE jobs SET status = 'pending', retries = retries + 1, started_at = NULL WHERE id = ?",
                (job_id,),
            )
            conn.commit()

    def stats(self) -> Dict:
        """Queue statistics."""
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT status, COUNT(*) as count FROM jobs GROUP BY status"
            ).fetchall()
            return {r["status"]: r["count"] for r in rows}

    def purge(self, age_hours: int = 48):
        """Remove old completed/failed jobs."""
        cutoff = time.time() - (age_hours * 3600)
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute(
                "DELETE FROM jobs WHERE status IN ('completed', 'failed') AND finished_at < ?",
                (cutoff,),
            )
            conn.commit()


if __name__ == "__main__":
    q = JobQueue()
    print("Queue stats:", q.stats())