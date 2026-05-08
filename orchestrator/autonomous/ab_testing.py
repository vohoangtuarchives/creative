"""
A/B Testing Framework for Creative House.
Tests title variants and tracks performance via lightweight JS + SQLite.
"""
import os
import sys
import json
import random
import sqlite3
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import BASE_DIR

DB_PATH = BASE_DIR / "data" / "ab_testing.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Title optimization patterns
TITLE_PATTERNS = {
    "number": "{N} điều bạn cần biết về {topic}",
    "question": "Tại sao {topic} lại {emotion}?",
    "how_to": "Cách {action} {topic} mà không cần {barrier}",
    "secret": "Bí mật {topic} mà {group} không muốn bạn biết",
    "myth": "Sự thật về {topic} - Không như bạn nghĩ",
    "urgency": "{topic}: Đừng bỏ lỡ cơ hội này",
    "story": "Tôi đã {action} {topic} và đây là điều xảy ra",
    "contrast": "{topic} - {positive} hay {negative}?",
}

EMOTION_WORDS = ["đáng sợ", "tuyệt vờ", "kinh ngạc", "bất ngờ", "điên rồ", "thông minh"]


class ABTestDB:
    """SQLite storage for A/B tests."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS ab_tests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    article_slug TEXT NOT NULL,
                    test_type TEXT DEFAULT 'title',  -- title, excerpt, thumbnail
                    variant_a TEXT NOT NULL,
                    variant_b TEXT NOT NULL,
                    winner TEXT,  -- 'a', 'b', or null
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    ended_at TEXT,
                    duration_hours INTEGER DEFAULT 48
                );

                CREATE TABLE IF NOT EXISTS ab_impressions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    test_id INTEGER NOT NULL,
                    variant TEXT NOT NULL,  -- 'a' or 'b'
                    session_id TEXT,
                    user_agent TEXT,
                    referrer TEXT,
                    ip_hash TEXT,  -- hashed IP for privacy
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS ab_clicks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    test_id INTEGER NOT NULL,
                    variant TEXT NOT NULL,
                    session_id TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_tests_slug ON ab_tests(article_slug);
                CREATE INDEX IF NOT EXISTS idx_impressions_test ON ab_impressions(test_id);
                CREATE INDEX IF NOT EXISTS idx_clicks_test ON ab_clicks(test_id);
            """)

    def create_test(self, article_slug: str, variant_a: str, variant_b: str,
                    test_type: str = "title", duration_hours: int = 48) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                """INSERT INTO ab_tests (article_slug, test_type, variant_a, variant_b, duration_hours)
                   VALUES (?, ?, ?, ?, ?)""",
                (article_slug, test_type, variant_a, variant_b, duration_hours)
            )
            conn.commit()
            return cur.lastrowid

    def get_active_tests(self) -> List[dict]:
        """Get tests that haven't ended yet."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT * FROM ab_tests
                   WHERE winner IS NULL
                   AND datetime(created_at, '+' || duration_hours || ' hours') > datetime('now')
                   ORDER BY created_at DESC"""
            ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(ab_tests)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def get_test(self, test_id: int) -> Optional[dict]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM ab_tests WHERE id = ?", (test_id,)
            ).fetchone()
            if not row:
                return None
            cols = [c[1] for c in conn.execute("PRAGMA table_info(ab_tests)").fetchall()]
            return dict(zip(cols, row))

    def record_impression(self, test_id: int, variant: str, session_id: str = None,
                          user_agent: str = None, referrer: str = None, ip_hash: str = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO ab_impressions (test_id, variant, session_id, user_agent, referrer, ip_hash)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (test_id, variant, session_id, user_agent, referrer, ip_hash)
            )
            conn.commit()

    def record_click(self, test_id: int, variant: str, session_id: str = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO ab_clicks (test_id, variant, session_id) VALUES (?, ?, ?)",
                (test_id, variant, session_id)
            )
            conn.commit()

    def get_stats(self, test_id: int) -> dict:
        """Get impression and click stats for a test."""
        with sqlite3.connect(self.db_path) as conn:
            imp_a = conn.execute(
                "SELECT COUNT(*) FROM ab_impressions WHERE test_id = ? AND variant = 'a'",
                (test_id,)
            ).fetchone()[0]
            imp_b = conn.execute(
                "SELECT COUNT(*) FROM ab_impressions WHERE test_id = ? AND variant = 'b'",
                (test_id,)
            ).fetchone()[0]
            click_a = conn.execute(
                "SELECT COUNT(*) FROM ab_clicks WHERE test_id = ? AND variant = 'a'",
                (test_id,)
            ).fetchone()[0]
            click_b = conn.execute(
                "SELECT COUNT(*) FROM ab_clicks WHERE test_id = ? AND variant = 'b'",
                (test_id,)
            ).fetchone()[0]

            ctr_a = (click_a / imp_a * 100) if imp_a > 0 else 0
            ctr_b = (click_b / imp_b * 100) if imp_b > 0 else 0

            return {
                "test_id": test_id,
                "impressions": {"a": imp_a, "b": imp_b},
                "clicks": {"a": click_a, "b": click_b},
                "ctr": {"a": round(ctr_a, 2), "b": round(ctr_b, 2)},
                "total_impressions": imp_a + imp_b,
                "total_clicks": click_a + click_b,
            }

    def finalize_test(self, test_id: int) -> dict:
        """End a test and determine winner."""
        stats = self.get_stats(test_id)
        ctr_a = stats["ctr"]["a"]
        ctr_b = stats["ctr"]["b"]

        # Need minimum sample size
        if stats["total_impressions"] < 20:
            return {
                "test_id": test_id,
                "winner": None,
                "reason": f"Insufficient data ({stats['total_impressions']} impressions)",
                "stats": stats,
            }

        winner = "a" if ctr_a >= ctr_b else "b"
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE ab_tests SET winner = ?, ended_at = datetime('now') WHERE id = ?",
                (winner, test_id)
            )
            conn.commit()

        return {
            "test_id": test_id,
            "winner": winner,
            "ctr_a": ctr_a,
            "ctr_b": ctr_b,
            "stats": stats,
        }

    def get_winners(self, limit: int = 50) -> List[dict]:
        """Get finalized tests with winners."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT * FROM ab_tests
                   WHERE winner IS NOT NULL
                   ORDER BY ended_at DESC
                   LIMIT ?""", (limit,)
            ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(ab_tests)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]


class TitleVariantGenerator:
    """Generate title variants using templates and heuristics."""

    def __init__(self):
        self.patterns = TITLE_PATTERNS

    def generate_variants(self, original_title: str, topic: str = "") -> tuple[str, str]:
        """
        Generate two title variants for A/B testing.
        Returns (variant_a, variant_b).
        """
        # Variant A: Keep original or slight enhancement
        variant_a = original_title

        # Variant B: Apply a pattern
        pattern_name = random.choice(list(self.patterns.keys()))
        pattern = self.patterns[pattern_name]

        # Extract topic if not provided
        if not topic:
            topic = original_title.split("–")[-1].split(":")[-1].strip()
            if len(topic) > 30:
                topic = topic[:30] + "..."

        emotion = random.choice(EMOTION_WORDS)
        action = random.choice(["học", "làm", "khám phá", "tìm hiểu", "đạt được"])
        barrier = random.choice(["tốn tiền", "tốn thờigian", "rời khỏi nhà", "có bằng cấp"])
        group = random.choice(["chuyên gia", "ngườtrong ngành", "công ty lớn", "giới truyền thông"])
        positive = random.choice(["tốt", "hiệu quả", "đáng tin cậy"])
        negative = random.choice(["xấu", "rủi ro", "lãng phí"])

        try:
            variant_b = pattern.format(
                N=random.randint(3, 10),
                topic=topic,
                emotion=emotion,
                action=action,
                barrier=barrier,
                group=group,
                positive=positive,
                negative=negative,
            )
        except KeyError:
            variant_b = f"{original_title} - Sự thật bạn chưa biết"

        # Ensure variant_b is reasonable length
        if len(variant_b) < 20 or len(variant_b) > 100:
            variant_b = f"{topic}: {emotion.title()} nhưng đáng đọc"

        return variant_a, variant_b

    def score_title(self, title: str) -> float:
        """Heuristic score for title quality (used when no A/B data)."""
        score = 0.0
        # Length
        if 30 <= len(title) <= 80:
            score += 20
        # Has number
        if any(c.isdigit() for c in title):
            score += 15
        # Has emotion word
        if any(w in title.lower() for w in EMOTION_WORDS):
            score += 15
        # Has question mark
        if "?" in title:
            score += 10
        # Has colon or dash
        if ":" in title or "–" in title or "-" in title:
            score += 10
        # Starts with verb or number
        first_word = title.split()[0].lower() if title else ""
        if first_word.isdigit() or first_word in ["cách", "tại", "bí", "sự", "tôi"]:
            score += 10
        return score


def create_ab_test_for_article(article: dict, db: ABTestDB = None) -> Optional[dict]:
    """
    Create an A/B test for a newly published article.
    Returns test info or None if article already has active test.
    """
    db = db or ABTestDB()
    slug = article.get("slug", "")
    title = article.get("title", "")
    topic = article.get("topic", "")

    # Check if already has active test
    active = db.get_active_tests()
    for test in active:
        if test["article_slug"] == slug:
            return None

    gen = TitleVariantGenerator()
    variant_a, variant_b = gen.generate_variants(title, topic)

    test_id = db.create_test(slug, variant_a, variant_b, test_type="title")
    return {
        "test_id": test_id,
        "slug": slug,
        "variant_a": variant_a,
        "variant_b": variant_b,
    }


def finalize_expired_tests(db: ABTestDB = None) -> List[dict]:
    """Find and finalize tests that have exceeded their duration."""
    db = db or ABTestDB()
    active = db.get_active_tests()
    # get_active_tests already filters by duration, so any returned test is still active
    # We need to check tests that are past duration but not finalized
    with sqlite3.connect(db.db_path) as conn:
        rows = conn.execute(
            """SELECT * FROM ab_tests
               WHERE winner IS NULL
               AND datetime(created_at, '+' || duration_hours || ' hours') <= datetime('now')"""
        ).fetchall()
        cols = [c[1] for c in conn.execute("PRAGMA table_info(ab_tests)").fetchall()]
        expired = [dict(zip(cols, row)) for row in rows]

    results = []
    for test in expired:
        result = db.finalize_test(test["id"])
        results.append(result)
    return results


def get_ab_test_js_data() -> str:
    """
    Generate JavaScript data for active A/B tests.
    This is embedded in index.html for client-side A/B testing.
    """
    db = ABTestDB()
    active = db.get_active_tests()
    tests = []
    for test in active:
        tests.append({
            "id": test["id"],
            "slug": test["article_slug"],
            "a": test["variant_a"],
            "b": test["variant_b"],
        })
    return json.dumps(tests, ensure_ascii=False)


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"

    db = ABTestDB()

    if cmd == "status":
        active = db.get_active_tests()
        print(f"Active tests: {len(active)}")
        for t in active:
            stats = db.get_stats(t["id"])
            print(f"\n  #{t['id']} {t['article_slug']}")
            print(f"    A ({stats['ctr']['a']}% CTR): {t['variant_a'][:60]}...")
            print(f"    B ({stats['ctr']['b']}% CTR): {t['variant_b'][:60]}...")

        winners = db.get_winners(limit=5)
        print(f"\nRecent winners ({len(winners)} total):")
        for w in winners[:5]:
            print(f"  #{w['id']} {w['article_slug']} → {w['winner'].upper()}")

    elif cmd == "finalize":
        results = finalize_expired_tests(db)
        for r in results:
            print(f"Test #{r['test_id']}: winner={r['winner']}, reason={r.get('reason', 'N/A')}")
