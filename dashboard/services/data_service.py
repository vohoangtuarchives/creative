"""Data service for the admin dashboard."""
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

# Ensure orchestrator is on path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "orchestrator"))

from config import BASE_DIR, CONTENT_DIR, LOGS_DIR, DATA_DIR


class DashboardDataService:
    """Unified data access for dashboard."""

    def __init__(self):
        self.content_dir = CONTENT_DIR
        self.logs_dir = LOGS_DIR
        self.data_dir = DATA_DIR

    # ── Novels ──
    def get_novels(self) -> List[Dict[str, Any]]:
        novels = []
        novels_dir = self.content_dir / "novels"
        if not novels_dir.exists():
            return novels
        for novel_dir in sorted(novels_dir.iterdir()):
            if not novel_dir.is_dir():
                continue
            bible_path = novel_dir / "story_bible.json"
            if not bible_path.exists():
                continue
            try:
                bible = json.loads(bible_path.read_text(encoding="utf-8"))
                meta = bible.get("meta", {})
                chapters_dir = novel_dir / "chapters"
                chapters = sorted(chapters_dir.glob("chapter_*.json")) if chapters_dir.exists() else []
                total_words = 0
                for ch_file in chapters:
                    try:
                        ch = json.loads(ch_file.read_text(encoding="utf-8"))
                        total_words += ch.get("word_count", 0)
                    except Exception:
                        pass
                novels.append({
                    "slug": meta.get("slug", novel_dir.name),
                    "title": meta.get("title", novel_dir.name),
                    "genre": ", ".join(meta.get("genre", [])),
                    "total_chapters_planned": meta.get("total_chapters_planned", 0),
                    "chapters_written": len(chapters),
                    "progress_pct": round(len(chapters) / max(meta.get("total_chapters_planned", 1), 1) * 100, 1),
                    "total_words": total_words,
                    "updated_at": meta.get("updated_at", ""),
                })
            except Exception as e:
                print(f"[DASHBOARD] Failed to load novel {novel_dir}: {e}")
        return novels

    def get_novel_detail(self, slug: str) -> Optional[Dict[str, Any]]:
        novel_dir = self.content_dir / "novels" / slug
        bible_path = novel_dir / "story_bible.json"
        if not bible_path.exists():
            return None
        bible = json.loads(bible_path.read_text(encoding="utf-8"))
        meta = bible.get("meta", {})
        chapters_dir = novel_dir / "chapters"
        chapter_list = []
        if chapters_dir.exists():
            for ch_file in sorted(chapters_dir.glob("chapter_*.json")):
                try:
                    ch = json.loads(ch_file.read_text(encoding="utf-8"))
                    chapter_list.append({
                        "number": ch.get("chapter_number", 0),
                        "title": ch.get("title", ""),
                        "word_count": ch.get("word_count", 0),
                        "published_at": ch.get("published_at", ""),
                    })
                except Exception:
                    pass
        return {
            "slug": slug,
            "title": meta.get("title", slug),
            "genre": meta.get("genre", []),
            "total_chapters_planned": meta.get("total_chapters_planned", 0),
            "chapters_written": len(chapter_list),
            "progress_pct": round(len(chapter_list) / max(meta.get("total_chapters_planned", 1), 1) * 100, 1),
            "chapters": chapter_list,
            "bible": bible,
        }

    # ── Articles ──
    def get_articles(self, limit: int = 500) -> List[Dict[str, Any]]:
        articles = []
        for fp in sorted(self.content_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                article = json.loads(fp.read_text(encoding="utf-8"))
                articles.append({
                    "slug": article.get("slug", fp.stem),
                    "title": article.get("title", ""),
                    "topic": article.get("topic", ""),
                    "tags": article.get("tags", []),
                    "word_count": article.get("word_count", 0),
                    "language": article.get("language", "vi"),
                    "created_at": article.get("created_at", ""),
                    "edited_at": article.get("edited_at", ""),
                    "thumbnail": article.get("thumbnail", ""),
                })
            except Exception:
                pass
            if len(articles) >= limit:
                break
        return articles

    # ── Costs ──
    def get_cost_summary(self, days: int = 7) -> Dict[str, Any]:
        db_path = self.logs_dir / "token_usage.db"
        if not db_path.exists():
            return {"total_cost": 0, "total_calls": 0, "total_tokens": 0, "daily": [], "by_provider": []}
        since = (datetime.now() - timedelta(days=days)).timestamp()
        with sqlite3.connect(str(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT COUNT(*) as calls, SUM(total_tokens) as tokens, SUM(estimated_cost) as cost FROM api_calls WHERE timestamp > ?",
                (since,),
            ).fetchone()
            daily = conn.execute(
                "SELECT date(datetime(timestamp, 'unixepoch')) as day, COUNT(*) as calls, SUM(estimated_cost) as cost FROM api_calls WHERE timestamp > ? GROUP BY day ORDER BY day DESC",
                (since,),
            ).fetchall()
            by_provider = conn.execute(
                "SELECT provider, COUNT(*) as calls, SUM(total_tokens) as tokens, SUM(estimated_cost) as cost FROM api_calls WHERE timestamp > ? GROUP BY provider ORDER BY cost DESC",
                (since,),
            ).fetchall()
        return {
            "period_days": days,
            "total_cost": round(row["cost"] or 0, 4),
            "total_calls": row["calls"] or 0,
            "total_tokens": row["tokens"] or 0,
            "daily": [dict(r) for r in daily],
            "by_provider": [dict(r) for r in by_provider],
        }

    def get_cost_today(self) -> float:
        db_path = self.logs_dir / "token_usage.db"
        if not db_path.exists():
            return 0.0
        since = (datetime.now() - timedelta(hours=24)).timestamp()
        with sqlite3.connect(str(db_path)) as conn:
            row = conn.execute(
                "SELECT SUM(estimated_cost) FROM api_calls WHERE timestamp > ?", (since,)
            ).fetchone()
        return round(row[0] or 0, 4)

    # ── Jobs ──
    def get_jobs(self, status: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
        db_path = self.logs_dir / "job_queue.db"
        if not db_path.exists():
            return []
        with sqlite3.connect(str(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            if status:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
        return [dict(r) for r in rows]

    def get_job_stats(self) -> Dict[str, int]:
        db_path = self.logs_dir / "job_queue.db"
        if not db_path.exists():
            return {"pending": 0, "running": 0, "completed": 0, "failed": 0, "total": 0}
        with sqlite3.connect(str(db_path)) as conn:
            rows = conn.execute("SELECT status, COUNT(*) as cnt FROM jobs GROUP BY status").fetchall()
        stats = {"pending": 0, "running": 0, "completed": 0, "failed": 0, "total": 0}
        for status, cnt in rows:
            stats[status] = cnt
            stats["total"] += cnt
        return stats

    # ── Health / Circuit Breakers ──
    def get_circuit_breakers(self) -> Dict[str, Any]:
        cb_path = self.logs_dir / "circuit_breakers.json"
        if not cb_path.exists():
            return {}
        try:
            return json.loads(cb_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def get_health_status(self) -> Dict[str, Any]:
        # Check disk
        import shutil
        disk = shutil.disk_usage("/")
        disk_pct = round((disk.used / disk.total) * 100, 1)
        # Check content counts
        articles = len(list(self.content_dir.glob("*.json")))
        novels_dir = self.content_dir / "novels"
        novels = len([d for d in novels_dir.iterdir() if d.is_dir()]) if novels_dir.exists() else 0
        cb = self.get_circuit_breakers()
        return {
            "disk_used_gb": round(disk.used / (1024**3), 1),
            "disk_total_gb": round(disk.total / (1024**3), 1),
            "disk_pct": disk_pct,
            "articles": articles,
            "novels": novels,
            "cost_today_usd": self.get_cost_today(),
            "circuit_breakers": cb,
            "circuit_open_count": sum(1 for v in cb.values() if v.get("state") == "open"),
        }

    # ── Topics ──
    def get_topics(self, limit: int = 100) -> List[Dict[str, Any]]:
        db_path = self.data_dir / "topic_selector.db"
        if not db_path.exists():
            return []
        with sqlite3.connect(str(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM topic_pool ORDER BY trend_score DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
