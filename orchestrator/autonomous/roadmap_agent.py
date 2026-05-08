"""
Autonomous Roadmap Agent.
Observes system state, generates improvement ideas, and auto-implements low-effort ones.
"""
import os
import sys
import json
import re
import sqlite3
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

DB_PATH = DATA_DIR / 'roadmap.db'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Effort thresholds
AUTO_IMPLEMENT_MAX_EFFORT = 3  # Effort 1-3: auto implement
GITHUB_ISSUE_MIN_EFFORT = 7    # Effort 7+: create GitHub issue


def _load_env():
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    if key not in os.environ:
                        os.environ[key] = val.strip('"\'')

_load_env()


class RoadmapDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS ideas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT,
                    impact INTEGER,  -- 1-10
                    effort INTEGER,  -- 1-10
                    category TEXT,   -- web, pipeline, content, infrastructure
                    status TEXT DEFAULT 'proposed',  -- proposed, approved, implemented, rejected
                    implementation TEXT,  -- code or commands executed
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    decided_at TEXT,
                    reason TEXT
                );

                CREATE TABLE IF NOT EXISTS system_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    observation_type TEXT,
                    data TEXT,  -- JSON
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_ideas_status ON ideas(status);
                CREATE INDEX IF NOT EXISTS idx_obs_type ON system_observations(observation_type);
            """)

    def add_idea(self, title: str, description: str, impact: int, effort: int,
                 category: str = "general") -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                """INSERT INTO ideas (title, description, impact, effort, category)
                   VALUES (?, ?, ?, ?, ?)""",
                (title, description, impact, effort, category)
            )
            conn.commit()
            return cur.lastrowid

    def update_idea(self, idea_id: int, status: str, reason: str = None,
                    implementation: str = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """UPDATE ideas SET status = ?, reason = ?, decided_at = datetime('now'),
                    implementation = COALESCE(?, implementation)
                   WHERE id = ?""",
                (status, reason, implementation, idea_id)
            )
            conn.commit()

    def get_pending_ideas(self) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM ideas WHERE status = 'proposed' ORDER BY impact DESC, effort ASC"
            ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(ideas)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def get_recent_implementations(self, limit: int = 10) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM ideas WHERE status = 'implemented' ORDER BY decided_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(ideas)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def add_observation(self, obs_type: str, data: dict):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO system_observations (observation_type, data) VALUES (?, ?)",
                (obs_type, json.dumps(data))
            )
            conn.commit()

    def get_observations(self, obs_type: str = None, limit: int = 50) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            if obs_type:
                rows = conn.execute(
                    "SELECT * FROM system_observations WHERE observation_type = ? ORDER BY created_at DESC LIMIT ?",
                    (obs_type, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM system_observations ORDER BY created_at DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(system_observations)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]


class SystemObserver:
    """Collects observations about the system state."""

    def __init__(self):
        self.db = RoadmapDB()

    def observe_all(self) -> dict:
        observations = {
            "timestamp": datetime.now().isoformat(),
            "content_stats": self._observe_content(),
            "api_health": self._observe_api(),
            "traffic": self._observe_traffic(),
            "system_resources": self._observe_resources(),
            "recent_errors": self._observe_errors(),
        }
        self.db.add_observation("full_system", observations)
        return observations

    def _observe_content(self) -> dict:
        from config import CONTENT_DIR
        articles = list(CONTENT_DIR.glob("*.json")) if CONTENT_DIR.exists() else []
        topics = {}
        for a in articles:
            try:
                with open(a) as f:
                    data = json.load(f)
                topic = data.get("topic", "unknown")
                topics[topic] = topics.get(topic, 0) + 1
            except Exception:
                pass
        return {
            "total_articles": len(articles),
            "topic_distribution": topics,
            "top_topic": max(topics, key=topics.get) if topics else None,
        }

    def _observe_api(self) -> dict:
        try:
            from autonomous.circuit_breaker import CircuitBreakerRegistry
            cb_report = CircuitBreakerRegistry.report_all()
            return {
                "providers": list(cb_report.keys()),
                "any_open": any(r.get("state") == "open" for r in cb_report.values()),
            }
        except Exception as e:
            return {"error": str(e)}

    def _observe_traffic(self) -> dict:
        # Simple heuristic: check nginx access log size
        log_file = Path("/var/log/nginx/access.log")
        if log_file.exists():
            size_mb = log_file.stat().st_size / (1024 * 1024)
            return {"access_log_mb": round(size_mb, 2)}
        return {"access_log_mb": 0}

    def _observe_resources(self) -> dict:
        try:
            import shutil
            disk = shutil.disk_usage("/")
            return {
                "disk_free_gb": round(disk.free / (1024**3), 2),
                "disk_total_gb": round(disk.total / (1024**3), 2),
            }
        except Exception as e:
            return {"error": str(e)}

    def _observe_errors(self) -> dict:
        log_file = LOGS_DIR / 'health_daemon.log'
        errors = []
        if log_file.exists():
            lines = log_file.read_text().split("\n")
            for line in lines[-100:]:
                if "UNHEALTHY" in line or "error" in line.lower():
                    errors.append(line.strip())
        return {"recent_errors": errors[-10:]}


class RoadmapAgent:
    """
    Self-directed agent that proposes and implements improvements.
    """

    def __init__(self):
        self.db = RoadmapDB()
        self.observer = SystemObserver()

    def generate_ideas(self, observations: dict = None) -> List[dict]:
        """Generate improvement ideas based on observations."""
        if observations is None:
            observations = self.observer.observe_all()

        ideas = []

        # Idea 1: Content diversity
        content_stats = observations.get("content_stats", {})
        topics = content_stats.get("topic_distribution", {})
        if topics and len(topics) < 5:
            ideas.append({
                "title": "Tăng đa dạng chủ đề",
                "description": f"Hiện chỉ có {len(topics)} chủ đề. Cần thêm ít nhất 3 chủ đề mới (sức khỏe, tài chính cá nhân, lịch sử).",
                "impact": 7,
                "effort": 2,
                "category": "content",
            })

        # Idea 2: API fallback optimization
        api_health = observations.get("api_health", {})
        if api_health.get("any_open"):
            ideas.append({
                "title": "Thêm provider backup thứ 3",
                "description": "Circuit breaker đang OPEN cho 1+ provider. Cần thêm OpenRouter làm fallback cuối.",
                "impact": 9,
                "effort": 3,
                "category": "infrastructure",
            })

        # Idea 3: Disk cleanup automation
        resources = observations.get("system_resources", {})
        disk_free = resources.get("disk_free_gb", 100)
        if disk_free < 10:
            ideas.append({
                "title": "Auto-compress media cũ",
                "description": f"Disk chỉ còn {disk_free}GB. Tự động chuyển media >30 ngày sang WebP và xóa bản gốc.",
                "impact": 8,
                "effort": 2,
                "category": "infrastructure",
            })

        # Idea 4: Traffic-based publishing frequency
        traffic = observations.get("traffic", {})
        log_mb = traffic.get("access_log_mb", 0)
        if log_mb > 50:  # High traffic
            ideas.append({
                "title": "Tăng tần suất publish lên 8x/ngày",
                "description": f"Traffic cao (log {log_mb}MB). Tăng frequency để tận dụng đà.",
                "impact": 7,
                "effort": 1,
                "category": "pipeline",
            })
        elif log_mb < 5:  # Low traffic
            ideas.append({
                "title": "Tối ưu SEO và social sharing",
                "description": f"Traffic thấp (log {log_mb}MB). Focus vào SEO meta tags, OpenGraph, sitemap updates.",
                "impact": 8,
                "effort": 2,
                "category": "web",
            })

        # Idea 5: Content quality improvement
        errors = observations.get("recent_errors", {})
        recent_errors = errors.get("recent_errors", [])
        if len(recent_errors) > 5:
            ideas.append({
                "title": "Cải thiện error handling trong pipeline",
                "description": f"{len(recent_errors)} lỗi gần đây. Thêm try-catch và retry logic chi tiết hơn.",
                "impact": 8,
                "effort": 4,
                "category": "pipeline",
            })

        # Idea 6: Novel engagement
        articles = content_stats.get("total_articles", 0)
        novel_dir = CONTENT_DIR / "novels"
        novel_chapters = 0
        if novel_dir.exists():
            for d in novel_dir.iterdir():
                if d.is_dir():
                    novel_chapters += len(list(d.glob("chapter_*.json")))
        if articles > 10 and novel_chapters < 5:
            ideas.append({
                "title": "Tăng tần suất novel pipeline",
                "description": f"Có {articles} bài blog nhưng chỉ {novel_chapters} chương truyện. Cân bằng nội dung.",
                "impact": 6,
                "effort": 1,
                "category": "content",
            })

        # Save ideas to DB
        saved = []
        for idea in ideas:
            idea_id = self.db.add_idea(
                idea["title"], idea["description"],
                idea["impact"], idea["effort"], idea["category"]
            )
            saved.append({"id": idea_id, **idea})
        return saved

    def decide_and_act(self, ideas: List[dict] = None) -> List[dict]:
        """
        Decide what to do with each idea and execute.
        Returns list of actions taken.
        """
        if ideas is None:
            ideas = self.db.get_pending_ideas()

        actions = []
        for idea in ideas:
            effort = idea.get("effort", 5)
            impact = idea.get("impact", 5)
            idea_id = idea["id"]

            if effort <= AUTO_IMPLEMENT_MAX_EFFORT and impact >= 5:
                result = self._auto_implement(idea)
                self.db.update_idea(
                    idea_id, "implemented",
                    reason=f"Auto-implemented: effort={effort}, impact={impact}",
                    implementation=result.get("commands", "")
                )
                actions.append({"idea_id": idea_id, "action": "implemented", "result": result})

            elif effort >= GITHUB_ISSUE_MIN_EFFORT:
                issue_url = self._create_github_issue(idea)
                self.db.update_idea(
                    idea_id, "approved",
                    reason=f"Created GitHub issue: effort={effort} too high for auto"
                )
                actions.append({"idea_id": idea_id, "action": "github_issue", "url": issue_url})

            else:
                self.db.update_idea(
                    idea_id, "approved",
                    reason=f"Queued for manual implementation: effort={effort}, impact={impact}"
                )
                actions.append({"idea_id": idea_id, "action": "queued"})

        return actions

    def _auto_implement(self, idea: dict) -> dict:
        """Automatically implement low-effort ideas."""
        title = idea["title"]
        category = idea.get("category", "")
        commands = []

        if "tần suất publish" in title.lower() or "frequency" in title.lower():
            # Adjust timer frequency
            if "8x" in title or "tăng" in title:
                commands.append("systemctl edit creative-house-pipeline.timer --drop-in=freq --set-property=OnCalendar='*-*-* 00,04,08,12,16,20:00:00'")
            else:
                commands.append("systemctl edit creative-house-pipeline.timer --drop-in=freq --set-property=OnCalendar='*-*-* 00,06,12,18:00:00'")

        elif "tăng tần suất novel" in title.lower():
            commands.append("systemctl edit creative-house-novel.timer --drop-in=freq --set-property=OnCalendar='*-*-* 00,06,12,18:00:00'")

        elif "seo" in title.lower() or "social sharing" in title.lower():
            # Trigger site rebuild with latest SEO
            commands.append(f"cd {BASE_DIR}/orchestrator && source venv/bin/activate && python -c 'from generate_site import SiteGenerator; SiteGenerator().build()'")

        elif "auto-compress" in title.lower() or "media" in title.lower():
            commands.append(f"find {MEDIA_DIR} -name '*.png' -mtime +30 -exec cwebp -q 85 {{}} -o {{}}.webp \\;")

        elif "đa dạng chủ đề" in title.lower() or "diversity" in title.lower():
            # Update topic pool
            new_topics = ["Sức khỏe tinh thần", "Tài chính cá nhân", "Lịch sử Việt Nam"]
            topic_file = DATA_DIR / 'topic_pool.json'
            topics = []
            if topic_file.exists():
                topics = json.loads(topic_file.read_text())
            topics.extend([{"topic": t, "category": "new"} for t in new_topics])
            topic_file.parent.mkdir(parents=True, exist_ok=True)
            topic_file.write_text(json.dumps(topics, ensure_ascii=False, indent=2))
            commands.append(f"Added {len(new_topics)} new topics to pool")

        else:
            commands.append("No automatic implementation available for this idea")

        return {
            "commands": "\n".join(commands),
            "executed": commands,
        }

    def _create_github_issue(self, idea: dict) -> Optional[str]:
        """Create a GitHub issue for high-effort ideas."""
        repo = os.getenv("GITHUB_REPO", "creative-house-ai/blog")
        token = os.getenv("GITHUB_TOKEN", "")
        if not token:
            return None

        try:
            import requests
            resp = requests.post(
                f"https://api.github.com/repos/{repo}/issues",
                headers={
                    "Authorization": f"token {token}",
                    "Accept": "application/vnd.github.v3+json",
                },
                json={
                    "title": f"[Auto] {idea['title']}",
                    "body": f"""## Mô tả
{idea['description']}

## Thông tin
- Impact: {idea['impact']}/10
- Effort: {idea['effort']}/10
- Category: {idea['category']}
- Proposed by: RoadmapAgent at {datetime.now().isoformat()}
""",
                    "labels": ["auto-generated", idea.get("category", "general")]
                },
                timeout=15,
            )
            if resp.status_code == 201:
                return resp.json().get("html_url")
        except Exception:
            pass
        return None

    def run_cycle(self) -> dict:
        """Full autonomous cycle: observe → think → act."""
        observations = self.observer.observe_all()
        ideas = self.generate_ideas(observations)
        actions = self.decide_and_act(ideas)
        return {
            "timestamp": datetime.now().isoformat(),
            "observations": observations,
            "ideas_generated": len(ideas),
            "actions_taken": actions,
        }


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "cycle"

    agent = RoadmapAgent()

    if cmd == "cycle":
        result = agent.run_cycle()
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))

    elif cmd == "status":
        db = RoadmapDB()
        pending = db.get_pending_ideas()
        recent = db.get_recent_implementations()
        print(f"Pending ideas: {len(pending)}")
        for i in pending[:5]:
            print(f"  #{i['id']} [{i['category']}] {i['title']} (I:{i['impact']} E:{i['effort']})")
        print(f"\nRecent implementations: {len(recent)}")
        for i in recent[:5]:
            print(f"  #{i['id']} {i['title']} → {i['status']}")

    elif cmd == "observe":
        obs = agent.observer.observe_all()
        print(json.dumps(obs, indent=2, ensure_ascii=False, default=str))
