"""
Content Quality Feedback Loop.
Re-evaluates published content after 7 days and generates improvement lessons.
"""
import os
import sys
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import BASE_DIR, CONTENT_DIR

DB_PATH = BASE_DIR / "data" / "feedback_loop.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Quality dimensions
QUALITY_DIMENSIONS = [
    "hook_strength",       # Mở bài có thu hút không
    "depth",               # Chiều sâu phân tích
    "originality",         # Tính mới/độc đáo
    "readability",         # Dễ đọc, cấu trúc rõ ràng
    "engagement_potential", # Khả năng tương tác
    "seo_optimization",    # Tối ưu SEO
]

LESSON_TEMPLATES = {
    "hook_strength": {
        "low": "Mở bài quá chung chung. Bài sau nên mở đầu bằng story, số liệu, hoặc câu hỏi gây sốc.",
        "high": "Mở bài rất tốt. Duy trì công thức này.",
    },
    "depth": {
        "low": "Thiếu chiều sâu. Cần thêm dẫn chứng, nghiên cứu, hoặc phân tích đa chiều.",
        "high": "Phân tích sâu sắc. Tiếp tục đà này.",
    },
    "originality": {
        "low": "Nội dung quá generic. Tìm góc nhìn mới hoặc ví dụ ít ngườbiết.",
        "high": "Góc nhìn độc đáo. Đây là điểm mạnh cần phát huy.",
    },
    "readability": {
        "low": "Cấu trúc bài rối. Cần thêm heading, bullet points, đoạn văn ngắn hơn.",
        "high": "Bài viết dễ đọc, cấu trúc tốt.",
    },
    "engagement_potential": {
        "low": "Thiếu tính tương tác. Thêm câu hỏi cuối bài, poll, hoặc kêu gọi hành động.",
        "high": "Bài có khả năng tương tác cao.",
    },
    "seo_optimization": {
        "low": "SEO yếu. Cần tối ưu title tag, meta description, internal links.",
        "high": "SEO tốt. Tiếp tục optimize keywords.",
    },
}


class FeedbackLoopDB:
    """SQLite storage for feedback loop data."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS content_evaluations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    article_slug TEXT NOT NULL,
                    evaluated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    overall_score REAL,
                    dimension_scores TEXT,  -- JSON
                    strengths TEXT,  -- JSON array
                    weaknesses TEXT,  -- JSON array
                    lessons TEXT,  -- JSON array
                    prompt_hash TEXT,  -- which prompt generated this
                    generation INTEGER  -- prompt generation number
                );

                CREATE TABLE IF NOT EXISTS lessons_learned (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lesson TEXT NOT NULL,
                    dimension TEXT,
                    frequency INTEGER DEFAULT 1,
                    first_seen TEXT DEFAULT CURRENT_TIMESTAMP,
                    last_seen TEXT DEFAULT CURRENT_TIMESTAMP,
                    applied BOOLEAN DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_eval_slug ON content_evaluations(article_slug);
                CREATE INDEX IF NOT EXISTS idx_lessons_dim ON lessons_learned(dimension);
            """)

    def save_evaluation(self, article_slug: str, overall_score: float,
                        dimension_scores: dict, strengths: list, weaknesses: list,
                        lessons: list, prompt_hash: str = None, generation: int = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO content_evaluations
                   (article_slug, overall_score, dimension_scores, strengths, weaknesses, lessons, prompt_hash, generation)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (article_slug, overall_score, json.dumps(dimension_scores),
                 json.dumps(strengths), json.dumps(weaknesses), json.dumps(lessons),
                 prompt_hash, generation)
            )
            conn.commit()

    def get_evaluations(self, article_slug: str = None, limit: int = 50) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            if article_slug:
                rows = conn.execute(
                    "SELECT * FROM content_evaluations WHERE article_slug = ? ORDER BY evaluated_at DESC",
                    (article_slug,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM content_evaluations ORDER BY evaluated_at DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(content_evaluations)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def add_lesson(self, lesson: str, dimension: str = None):
        """Add or update a lesson."""
        with sqlite3.connect(self.db_path) as conn:
            existing = conn.execute(
                "SELECT id, frequency FROM lessons_learned WHERE lesson = ?",
                (lesson,)
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE lessons_learned SET frequency = ?, last_seen = datetime('now') WHERE id = ?",
                    (existing[1] + 1, existing[0])
                )
            else:
                conn.execute(
                    "INSERT INTO lessons_learned (lesson, dimension) VALUES (?, ?)",
                    (lesson, dimension)
                )
            conn.commit()

    def get_lessons(self, dimension: str = None, min_frequency: int = 1, limit: int = 20) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            if dimension:
                rows = conn.execute(
                    """SELECT * FROM lessons_learned
                       WHERE dimension = ? AND frequency >= ?
                       ORDER BY frequency DESC, last_seen DESC
                       LIMIT ?""",
                    (dimension, min_frequency, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM lessons_learned
                       WHERE frequency >= ?
                       ORDER BY frequency DESC, last_seen DESC
                       LIMIT ?""",
                    (min_frequency, limit)
                ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(lessons_learned)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]


class ContentEvaluator:
    """Evaluates content quality using heuristics and LLM."""

    def __init__(self):
        self.db = FeedbackLoopDB()

    def evaluate_article(self, article: dict) -> dict:
        """
        Evaluate an article across multiple dimensions.
        Returns evaluation result.
        """
        content = article.get("content", "")
        title = article.get("title", "")
        excerpt = article.get("excerpt", "")

        scores = {}

        # Hook strength: first 200 chars
        opening = content[:200] if content else ""
        scores["hook_strength"] = self._score_hook(opening, title)

        # Depth: presence of analysis markers
        scores["depth"] = self._score_depth(content)

        # Originality: uniqueness markers
        scores["originality"] = self._score_originality(content, title)

        # Readability: structure
        scores["readability"] = self._score_readability(content)

        # Engagement: calls to action, questions
        scores["engagement_potential"] = self._score_engagement(content)

        # SEO
        scores["seo_optimization"] = self._score_seo(article)

        # Calculate overall
        overall = sum(scores.values()) / len(scores)

        # Identify strengths and weaknesses
        strengths = [dim for dim, score in scores.items() if score >= 7]
        weaknesses = [dim for dim, score in scores.items() if score <= 4]

        # Generate lessons
        lessons = []
        for dim in weaknesses:
            lesson = LESSON_TEMPLATES.get(dim, {}).get("low", f"Cần cải thiện {dim}")
            lessons.append(lesson)
            self.db.add_lesson(lesson, dim)
        for dim in strengths:
            lesson = LESSON_TEMPLATES.get(dim, {}).get("high", f"{dim} tốt")
            # Only add positive lesson if not already tracked
            existing = [l for l in lessons if dim in l]
            if not existing:
                lessons.append(lesson)

        return {
            "overall_score": round(overall, 2),
            "dimension_scores": scores,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "lessons": lessons,
        }

    def _score_hook(self, opening: str, title: str) -> float:
        score = 5.0
        # Story opening
        if any(w in opening.lower() for w in ["tôi", "mình", "chúng tôi", "một hôm"]):
            score += 2
        # Data opening
        if any(c.isdigit() for c in opening[:100]):
            score += 1.5
        # Question opening
        if "?" in opening[:100]:
            score += 1.5
        # Strong emotion words
        strong = ["đáng sợ", "kinh hoàng", "không thể tin", "bí mật", "sốc"]
        if any(w in opening.lower() for w in strong):
            score += 1
        return min(score, 10)

    def _score_depth(self, content: str) -> float:
        score = 5.0
        # Citations/references
        if any(w in content for w in ["theo", "nghiên cứu", "báo cáo", "số liệu"]):
            score += 1.5
        # Multiple perspectives
        if any(w in content for w in ["tuy nhiên", "mặt khác", "ngược lại", "một số ngườcho rằng"]):
            score += 1.5
        # Deep analysis markers
        if content.count("##") >= 3:
            score += 1
        # Examples
        if content.count("ví dụ") >= 2 or content.count("chẳng hạn") >= 2:
            score += 1
        return min(score, 10)

    def _score_originality(self, content: str, title: str) -> float:
        score = 5.0
        # Personal experience
        if any(w in content.lower() for w in ["tôi đã", "mình từng", "trải nghiệm của tôi"]):
            score += 2
        # Unique angle
        if any(w in title.lower() for w in ["bí mật", "sự thật", "góc nhìn", "chưa ai biết"]):
            score += 1.5
        # Contrarian view
        if any(w in content.lower() for w in ["điều mà ít ai biết", "thực tế khác xa", "phá vỡ định kiến"]):
            score += 1.5
        return min(score, 10)

    def _score_readability(self, content: str) -> float:
        score = 5.0
        # Paragraph length
        paragraphs = [p for p in content.split("\n\n") if p.strip()]
        avg_len = sum(len(p) for p in paragraphs) / max(len(paragraphs), 1)
        if avg_len < 300:
            score += 1.5
        # Headings
        if "##" in content:
            score += 1
        # Lists
        if any(line.strip().startswith(("- ", "* ", "1. ")) for line in content.split("\n")):
            score += 1
        # Bold/italic
        if "**" in content or "_" in content:
            score += 0.5
        # Short sentences ratio
        sentences = content.replace("!", ".").replace("?", ".").split(".")
        short_ratio = sum(1 for s in sentences if 10 < len(s.strip()) < 80) / max(len(sentences), 1)
        if short_ratio > 0.6:
            score += 1
        return min(score, 10)

    def _score_engagement(self, content: str) -> float:
        score = 5.0
        # Questions to reader
        questions = content.count("?")
        if questions >= 3:
            score += 1.5
        # Call to action
        if any(w in content.lower()[-500:] for w in ["bạn nghĩ sao", "hãy chia sẻ", "để lại bình luận", "theo dõi"]):
            score += 2
        # Controversial topics
        if any(w in content.lower() for w in ["đúng hay sai", "nên hay không", "tốt hay xấu"]):
            score += 1
        # Practical tips
        if content.count("**") >= 5:
            score += 0.5
        return min(score, 10)

    def _score_seo(self, article: dict) -> float:
        score = 5.0
        title = article.get("title", "")
        excerpt = article.get("excerpt", "")
        tags = article.get("tags", [])
        # Title length
        if 30 <= len(title) <= 70:
            score += 1
        # Excerpt length
        if 100 <= len(excerpt) <= 300:
            score += 1
        # Has tags
        if len(tags) >= 3:
            score += 1
        # Keyword in title
        topic = article.get("topic", "").lower()
        if topic and topic in title.lower():
            score += 1
        # Has thumbnail
        if article.get("thumbnail"):
            score += 1
        return min(score, 10)


def run_feedback_loop(days_old: int = 7):
    """
    Run the feedback loop on articles published N days ago.
    This should be called daily by a timer.
    """
    db = FeedbackLoopDB()
    evaluator = ContentEvaluator()

    cutoff = datetime.now() - timedelta(days=days_old)
    results = []

    if not CONTENT_DIR.exists():
        return results

    for filepath in CONTENT_DIR.glob("*.json"):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                article = json.load(f)

            # Check if article is old enough
            created = article.get("created_at", "")
            if not created:
                continue
            try:
                created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            except ValueError:
                continue

            if created_dt < cutoff:
                slug = article.get("slug", filepath.stem)

                # Check if already evaluated
                existing = db.get_evaluations(slug)
                if existing:
                    continue

                # Evaluate
                evaluation = evaluator.evaluate_article(article)

                # Get prompt info if available
                prompt_hash = article.get("prompt_hash")
                generation = article.get("prompt_generation")

                db.save_evaluation(
                    slug,
                    evaluation["overall_score"],
                    evaluation["dimension_scores"],
                    evaluation["strengths"],
                    evaluation["weaknesses"],
                    evaluation["lessons"],
                    prompt_hash,
                    generation,
                )

                results.append({
                    "slug": slug,
                    "score": evaluation["overall_score"],
                    "strengths": evaluation["strengths"],
                    "weaknesses": evaluation["weaknesses"],
                })
        except Exception as e:
            print(f"Error evaluating {filepath}: {e}")

    return results


def generate_lesson_summary() -> str:
    """Generate a summary of lessons learned for prompt improvement."""
    db = FeedbackLoopDB()
    lessons = db.get_lessons(min_frequency=2, limit=20)

    if not lessons:
        return "Chưa có đủ dữ liệu để rút ra bài học."

    lines = ["📊 BÀI HỌC TỪ FEEDBACK LOOP", "=" * 40]

    # Group by dimension
    by_dimension = {}
    for lesson in lessons:
        dim = lesson.get("dimension") or "general"
        by_dimension.setdefault(dim, []).append(lesson)

    for dim, items in by_dimension.items():
        lines.append(f"\n🔹 {dim.upper()}")
        for item in items:
            lines.append(f"   ({item['frequency']}×) {item['lesson']}")

    # Top lessons to apply
    lines.append("\n🎯 ƯU TIÊN ÁP DỤNG:")
    for lesson in lessons[:5]:
        lines.append(f"   - {lesson['lesson']}")

    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"

    if cmd == "run":
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
        results = run_feedback_loop(days)
        print(f"Evaluated {len(results)} articles")
        for r in results:
            print(f"  {r['slug']}: {r['score']}/10")
            if r['weaknesses']:
                print(f"    Weaknesses: {', '.join(r['weaknesses'])}")

    elif cmd == "summary":
        print(generate_lesson_summary())

    elif cmd == "evaluate":
        slug = sys.argv[2] if len(sys.argv) > 2 else None
        if slug:
            filepath = CONTENT_DIR / f"{slug}.json"
            if filepath.exists():
                with open(filepath) as f:
                    article = json.load(f)
                evaluator = ContentEvaluator()
                result = evaluator.evaluate_article(article)
                print(json.dumps(result, indent=2, ensure_ascii=False))
            else:
                print(f"Article not found: {slug}")
