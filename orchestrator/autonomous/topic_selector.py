"""
Autonomous Topic Selector.
Chooses topics based on trending data, content gaps, and historical performance.
"""
import os
import sys
import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import DATA_DIR

DB_PATH = DATA_DIR / 'topic_selector.db'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Static topic pool with metadata
DEFAULT_TOPIC_POOL = [
    # Technology
    {"topic": "AI thay thế công việc", "category": "Công nghệ", "trend_score": 9, "saturation": "high"},
    {"topic": "ChatGPT tips nâng cao", "category": "Công nghệ", "trend_score": 7, "saturation": "high"},
    {"topic": "Blockchain ứng dụng thực tế", "category": "Công nghệ", "trend_score": 6, "saturation": "medium"},
    {"topic": "Low-code/no-code tools", "category": "Công nghệ", "trend_score": 7, "saturation": "medium"},
    {"topic": "Cybersecurity cho ngườbình thường", "category": "Công nghệ", "trend_score": 8, "saturation": "low"},
    {"topic": "Web3 và decentralized internet", "category": "Công nghệ", "trend_score": 6, "saturation": "medium"},

    # Psychology / Self-improvement
    {"topic": "Thói quen morning routine", "category": "Tâm lý", "trend_score": 8, "saturation": "high"},
    {"topic": "Dopamine detox", "category": "Tâm lý", "trend_score": 9, "saturation": "medium"},
    {"topic": "EQ vs IQ trong công việc", "category": "Tâm lý", "trend_score": 7, "saturation": "medium"},
    {"topic": "Impostor syndrome", "category": "Tâm lý", "trend_score": 7, "saturation": "medium"},
    {"topic": "Decision fatigue", "category": "Tâm lý", "trend_score": 6, "saturation": "low"},
    {"topic": "Toxic positivity", "category": "Tâm lý", "trend_score": 7, "saturation": "low"},

    # Business / Startup
    {"topic": "Khởi nghiệp với vốn 0 đồng", "category": "Khởi nghiệp", "trend_score": 8, "saturation": "medium"},
    {"topic": "Side hustle ideas 2025", "category": "Khởi nghiệp", "trend_score": 9, "saturation": "high"},
    {"topic": "Personal branding", "category": "Khởi nghiệp", "trend_score": 7, "saturation": "medium"},
    {"topic": "Remote work productivity", "category": "Khởi nghiệp", "trend_score": 7, "saturation": "medium"},
    {"topic": "Freelancing vs full-time", "category": "Khởi nghiệp", "trend_score": 6, "saturation": "low"},

    # Lifestyle / Travel
    {"topic": "Du lịch bụi Đông Nam Á", "category": "Du lịch", "trend_score": 7, "saturation": "medium"},
    {"topic": "Minimalism lifestyle", "category": "Lifestyle", "trend_score": 6, "saturation": "medium"},
    {"topic": "Digital nomad Việt Nam", "category": "Lifestyle", "trend_score": 8, "saturation": "low"},
    {"topic": "Sustainable living", "category": "Lifestyle", "trend_score": 7, "saturation": "low"},

    # Health
    {"topic": "Ngủ đủ giấc và productivity", "category": "Sức khỏe", "trend_score": 8, "saturation": "medium"},
    {"topic": "Intermittent fasting", "category": "Sức khỏe", "trend_score": 7, "saturation": "medium"},
    {"topic": "Mental health awareness", "category": "Sức khỏe", "trend_score": 9, "saturation": "medium"},

    # History / Culture
    {"topic": "Lịch sử Việt Nam ít ngườbiết", "category": "Lịch sử", "trend_score": 7, "saturation": "low"},
    {"topic": "Văn hóa làng quê Bắc Bộ", "category": "Văn hóa", "trend_score": 6, "saturation": "low"},
]


class TopicDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS topic_pool (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT UNIQUE NOT NULL,
                    category TEXT,
                    trend_score INTEGER DEFAULT 5,
                    saturation TEXT DEFAULT 'medium',
                    times_used INTEGER DEFAULT 0,
                    last_used TEXT,
                    avg_score REAL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS topic_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    article_slug TEXT,
                    score REAL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS trending_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT,
                    topics TEXT,  -- JSON
                    fetched_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def init_default_pool(self):
        """Load default topics into DB."""
        with sqlite3.connect(self.db_path) as conn:
            for t in DEFAULT_TOPIC_POOL:
                conn.execute(
                    """INSERT OR IGNORE INTO topic_pool (topic, category, trend_score, saturation)
                       VALUES (?, ?, ?, ?)""",
                    (t["topic"], t["category"], t["trend_score"], t["saturation"])
                )
            conn.commit()

    def get_pool(self) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM topic_pool ORDER BY trend_score DESC, times_used ASC"
            ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(topic_pool)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def record_usage(self, topic: str, article_slug: str = None, score: float = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE topic_pool SET times_used = times_used + 1, last_used = datetime('now') WHERE topic = ?",
                (topic,)
            )
            if article_slug:
                conn.execute(
                    "INSERT INTO topic_history (topic, article_slug, score) VALUES (?, ?, ?)",
                    (topic, article_slug, score)
                )
            conn.commit()

    def get_gap_topics(self, min_score: float = 6.0) -> List[dict]:
        """Find high-trend, low-saturation topics that haven't been used much."""
        pool = self.get_pool()
        gaps = []
        for t in pool:
            if t["saturation"] == "low" and t["trend_score"] >= min_score and t["times_used"] < 2:
                gaps.append(t)
        return gaps

    def get_category_distribution(self) -> dict:
        """Get current category distribution from content."""
        from config import CONTENT_DIR
        dist = {}
        if CONTENT_DIR.exists():
            for f in CONTENT_DIR.glob("*.json"):
                try:
                    with open(f) as fh:
                        data = json.load(fh)
                    cat = data.get("topic", "unknown")
                    dist[cat] = dist.get(cat, 0) + 1
                except Exception:
                    pass
        return dist

    def cache_trending(self, source: str, topics: List[dict]):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO trending_cache (source, topics) VALUES (?, ?)",
                (source, json.dumps(topics, ensure_ascii=False))
            )
            # Keep only last 10
            conn.execute(
                "DELETE FROM trending_cache WHERE id NOT IN (SELECT id FROM trending_cache ORDER BY fetched_at DESC LIMIT 10)"
            )
            conn.commit()


class TopicSelector:
    """Intelligent topic selection with gap analysis."""

    def __init__(self):
        self.db = TopicDB()
        self.db.init_default_pool()

    def select_topic(self, strategy: str = "balanced") -> dict:
        """
        Select next topic based on strategy.
        
        Strategies:
        - balanced: Mix of trending, gaps, and underrepresented categories
        - trending: Highest trend score
        - gap: Low saturation, high potential
        - exploration: Completely new category
        """
        pool = self.db.get_pool()
        if not pool:
            return random.choice(DEFAULT_TOPIC_POOL)

        if strategy == "trending":
            weights = [t["trend_score"] * 2 - t["times_used"] for t in pool]

        elif strategy == "gap":
            gaps = self.db.get_gap_topics()
            if gaps:
                return random.choice(gaps)
            weights = [10 if t["saturation"] == "low" else 5 if t["saturation"] == "medium" else 1
                       for t in pool]

        elif strategy == "exploration":
            # Pick category with least content
            dist = self.db.get_category_distribution()
            cat_counts = {}
            for t in pool:
                cat = t["category"]
                cat_counts[cat] = cat_counts.get(cat, 0) + dist.get(cat, 0)
            rarest_cat = min(cat_counts, key=cat_counts.get) if cat_counts else None
            if rarest_cat:
                candidates = [t for t in pool if t["category"] == rarest_cat and t["times_used"] < 2]
                if candidates:
                    return random.choice(candidates)
            weights = [1 for _ in pool]

        else:  # balanced
            cat_dist = self.db.get_category_distribution()
            weights = []
            for t in pool:
                w = t["trend_score"] * 2
                # Penalize overused topics
                w -= t["times_used"] * 3
                # Boost underrepresented categories
                cat_count = cat_dist.get(t["category"], 0)
                if cat_count < 2:
                    w += 5
                # Boost low saturation
                if t["saturation"] == "low":
                    w += 3
                weights.append(max(w, 1))

        # Weighted random selection
        total = sum(weights)
        r = random.uniform(0, total)
        cumsum = 0
        for t, w in zip(pool, weights):
            cumsum += w
            if r <= cumsum:
                return t

        return pool[0]

    def suggest_series(self, length: int = 3) -> List[dict]:
        """Suggest a series of related topics."""
        base = self.select_topic(strategy="gap")
        series = [base]
        pool = self.db.get_pool()

        # Find related topics in same category
        related = [t for t in pool
                   if t["category"] == base["category"]
                   and t["topic"] != base["topic"]
                   and t["times_used"] < 2]

        if len(related) >= length - 1:
            series.extend(random.sample(related, length - 1))
        else:
            series.extend(related)
            # Fill with random from pool
            remaining = [t for t in pool if t not in series]
            series.extend(random.sample(remaining, min(length - len(series), len(remaining))))

        return series[:length]

    def should_pivot(self, recent_scores: List[float], threshold: float = 5.0) -> bool:
        """
        Decide if we should pivot to a new topic area.
        Returns True if recent content scores are consistently low.
        """
        if len(recent_scores) < 3:
            return False
        avg = sum(recent_scores) / len(recent_scores)
        return avg < threshold

    def record_and_select(self, article_slug: str = None, score: float = None,
                          strategy: str = "balanced") -> dict:
        """Record previous topic performance and select next."""
        if article_slug:
            # Find which topic was used
            with sqlite3.connect(self.db.db_path) as conn:
                row = conn.execute(
                    "SELECT topic FROM topic_history WHERE article_slug = ? ORDER BY created_at DESC LIMIT 1",
                    (article_slug,)
                ).fetchone()
                if row:
                    self.db.record_usage(row[0], article_slug, score)

        return self.select_topic(strategy)


def get_next_topic(strategy: str = "balanced") -> dict:
    """Convenience function to get next topic."""
    selector = TopicSelector()
    return selector.select_topic(strategy)


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "next"

    selector = TopicSelector()

    if cmd == "next":
        strategy = sys.argv[2] if len(sys.argv) > 2 else "balanced"
        topic = selector.select_topic(strategy)
        print(json.dumps(topic, ensure_ascii=False, indent=2))

    elif cmd == "series":
        length = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        series = selector.suggest_series(length)
        print(f"Series suggestion ({length} parts):")
        for i, t in enumerate(series, 1):
            print(f"  {i}. [{t['category']}] {t['topic']} (trend:{t['trend_score']}, used:{t['times_used']})")

    elif cmd == "pool":
        pool = selector.db.get_pool()
        print(f"Topic pool: {len(pool)} topics")
        for t in pool[:10]:
            print(f"  [{t['category']}] {t['topic']} | trend:{t['trend_score']} | used:{t['times_used']} | saturation:{t['saturation']}")

    elif cmd == "gaps":
        gaps = selector.db.get_gap_topics()
        print(f"Gap opportunities: {len(gaps)}")
        for t in gaps:
            print(f"  [{t['category']}] {t['topic']} (trend:{t['trend_score']})")

    elif cmd == "pivot":
        scores = [float(x) for x in sys.argv[2:]] if len(sys.argv) > 2 else [4.5, 5.0, 4.0]
        should = selector.should_pivot(scores)
        print(f"Recent scores: {scores} → Should pivot: {should}")
