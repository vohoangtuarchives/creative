"""
Prompt Evolution Engine - Genetic algorithm for prompt optimization.
Mutates, evaluates, and evolves system prompts based on content performance.
"""
import os
import sys
import json
import random
import hashlib
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Callable
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

sys.path.insert(0, str(Path(__file__).parent.parent))

DB_PATH = DATA_DIR / 'prompt_evolution.db'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Default mutations for Vietnamese content
MUTATION_TEMPLATES = [
    "Viết với giọng điệu thân mật, như đang trò chuyện với bạn thân",
    "Đưa ra ít nhất 2 ví dụ cụ thể từ thực tế Việt Nam",
    "Mở đầu bằng một câu chuyện cá nhân hoặc anecdote gây tò mò",
    "Kết thúc bằng một câu hỏi mở để khuyến khích độc giả suy nghĩ",
    "Sử dụng phép so sánh ẩn dụ để giải thích khái niệm phức tạp",
    "Thêm số liệu thống kê hoặc nghiên cứu khoa học để tăng độ tin cậy",
    "Viết ngắn gọn, mỗi đoạn không quá 3 câu, dùng bullet points",
    "Dùng giọng điệu phản biện, thách thức quan điểm phổ biến một cách có lý trí",
    "Thêm yếu tố hài hước hoặc châm biếm nhẹ nhàng",
    "Mô tả bằng ngôn ngữ giác quan: nhìn, nghe, ngửi, nếm, chạm",
    "Viết theo cấu trúc: Vấn đề → Giải pháp → Kết quả → Bài học",
    "Tăng tính cấp thiết: tại sao độc giả CẦN đọc bài này NGAY BÂY GIỜ",
]

PROMPT_CATEGORIES = {
    "blog_writer": "System prompt cho agent viết blog",
    "blog_editor": "System prompt cho agent biên tập blog",
    "novel_chapter": "System prompt cho ChapterWriter",
    "novel_editor": "System prompt cho NovelEditor",
    "title_generator": "System prompt cho agent tạo title",
}


def get_default_prompt(category: str) -> str:
    """Load current prompt from codebase or return default."""
    prompt_file = BASE_DIR / 'orchestrator' / 'prompts' / f"{category}.txt"
    if prompt_file.exists():
        return prompt_file.read_text(encoding="utf-8")
    # Fallback defaults
    defaults = {
        "blog_writer": (
            "Bạn là một nhà báo chuyên nghiệp viết bằng tiếng Việt. "
            "Viết bài blog hấp dẫn, có chiều sâu, dùng dẫn chứng cụ thể. "
            "Mỗi bài 2000-3000 từ. Có mở bài thu hút, thân bài logic, kết bài sâu sắc."
        ),
        "blog_editor": (
            "Bạn là biên tập viên cấp cao. Kiểm tra ngữ pháp, logic, cấu trúc. "
            "Đề xuất cải thiện rõ ràng, không chỉ sửa lỗi chính tả."
        ),
        "novel_chapter": (
            "Bạn là tiểu thuyết gia viết truyện mạt thế. Mỗi chương 3000-5000 chữ. "
            "Mô tả 5 giác quan, 3 đoạn độc thoại nội tâm, cảnh chiến đấu căng thẳng."
        ),
        "title_generator": (
            "Tạo 5 tiêu đề hấp dẫn, click-worthy nhưng không clickbait. "
            "Dùng số liệu, câu hỏi, hoặc từ ngữ gây tò mò."
        ),
    }
    return defaults.get(category, "Bạn là một AI writer chuyên nghiệp.")


class PromptEvolutionDB:
    """SQLite storage for prompt variants and their fitness scores."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS prompt_variants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    prompt_hash TEXT UNIQUE NOT NULL,
                    prompt_text TEXT NOT NULL,
                    parent_hash TEXT,
                    mutation TEXT,
                    generation INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS fitness_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prompt_hash TEXT NOT NULL,
                    article_slug TEXT,
                    score REAL NOT NULL,
                    metrics TEXT,  -- JSON: word_count, read_time, seo_score, etc.
                    evaluated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS generation_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    generation INTEGER NOT NULL,
                    population_size INTEGER,
                    best_score REAL,
                    best_prompt_hash TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_variants_category ON prompt_variants(category);
                CREATE INDEX IF NOT EXISTS idx_fitness_hash ON fitness_scores(prompt_hash);
            """)

    def save_variant(self, category: str, prompt: str, parent_hash: str = None,
                     mutation: str = None, generation: int = 0) -> str:
        prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()[:16]
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR IGNORE INTO prompt_variants
                   (category, prompt_hash, prompt_text, parent_hash, mutation, generation)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (category, prompt_hash, prompt, parent_hash, mutation, generation)
            )
            conn.commit()
        return prompt_hash

    def get_variant(self, prompt_hash: str) -> Optional[dict]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM prompt_variants WHERE prompt_hash = ?", (prompt_hash,)
            ).fetchone()
            if row:
                return dict(zip([c[1] for c in conn.execute(
                    "PRAGMA table_info(prompt_variants)").fetchall()], row))
            return None

    def get_active_prompt(self, category: str) -> Optional[dict]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM prompt_variants WHERE category = ? AND is_active = 1 ORDER BY id DESC LIMIT 1",
                (category,)
            ).fetchone()
            if row:
                cols = [c[1] for c in conn.execute("PRAGMA table_info(prompt_variants)").fetchall()]
                return dict(zip(cols, row))
            return None

    def set_active(self, prompt_hash: str):
        with sqlite3.connect(self.db_path) as conn:
            variant = conn.execute(
                "SELECT category FROM prompt_variants WHERE prompt_hash = ?", (prompt_hash,)
            ).fetchone()
            if variant:
                category = variant[0]
                conn.execute(
                    "UPDATE prompt_variants SET is_active = 0 WHERE category = ?", (category,)
                )
                conn.execute(
                    "UPDATE prompt_variants SET is_active = 1 WHERE prompt_hash = ?", (prompt_hash,)
                )
                conn.commit()

    def record_fitness(self, prompt_hash: str, score: float, article_slug: str = None, metrics: dict = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO fitness_scores (prompt_hash, article_slug, score, metrics)
                   VALUES (?, ?, ?, ?)""",
                (prompt_hash, article_slug, score, json.dumps(metrics) if metrics else None)
            )
            conn.commit()

    def get_fitness(self, prompt_hash: str) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM fitness_scores WHERE prompt_hash = ? ORDER BY evaluated_at DESC",
                (prompt_hash,)
            ).fetchall()
            cols = [c[0] for c in conn.execute("PRAGMA table_info(fitness_scores)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def get_population(self, category: str, generation: int = None, limit: int = 20) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            if generation is not None:
                rows = conn.execute(
                    """SELECT v.*, AVG(f.score) as avg_score
                       FROM prompt_variants v
                       LEFT JOIN fitness_scores f ON v.prompt_hash = f.prompt_hash
                       WHERE v.category = ? AND v.generation = ?
                       GROUP BY v.prompt_hash
                       ORDER BY avg_score DESC
                       LIMIT ?""",
                    (category, generation, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT v.*, AVG(f.score) as avg_score
                       FROM prompt_variants v
                       LEFT JOIN fitness_scores f ON v.prompt_hash = f.prompt_hash
                       WHERE v.category = ?
                       GROUP BY v.prompt_hash
                       ORDER BY avg_score DESC
                       LIMIT ?""",
                    (category, limit)
                ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(prompt_variants)").fetchall()]
            cols.append("avg_score")
            return [dict(zip(cols, row)) for row in rows]

    def log_generation(self, category: str, generation: int, population_size: int,
                       best_score: float, best_hash: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO generation_log (category, generation, population_size, best_score, best_prompt_hash)
                   VALUES (?, ?, ?, ?, ?)""",
                (category, generation, population_size, best_score, best_hash)
            )
            conn.commit()


class PromptEvolution:
    """
    Genetic algorithm for evolving prompts.
    Each generation: mutate → evaluate → select → breed.
    """

    def __init__(self, category: str, db: PromptEvolutionDB = None):
        self.category = category
        self.db = db or PromptEvolutionDB()
        self.mutations = MUTATION_TEMPLATES

    def mutate(self, prompt: str, n_mutations: int = 1) -> tuple[str, str]:
        """
        Create a mutated variant of prompt.
        Returns (new_prompt, mutation_description).
        """
        chosen = random.sample(self.mutations, min(n_mutations, len(self.mutations)))
        additions = "\n\n".join(f"[MUTATION] {m}" for m in chosen)
        new_prompt = prompt + "\n\n" + additions
        return new_prompt, " | ".join(chosen)

    def calculate_fitness(self, article: dict) -> tuple[float, dict]:
        """
        Calculate fitness score for an article.
        Returns (score, metrics_dict).
        
        Score components:
        - word_count: optimal 2000-3000 words (blog) or 3000-5000 (novel)
        - title_quality: length, keywords, emotion words
        - structure: has h2, h3, list, etc.
        - engagement_proxy: based on topic trending
        """
        metrics = {}
        score = 0.0

        # Word count score
        wc = article.get("word_count", 0)
        if self.category in ("blog_writer", "blog_editor"):
            optimal = 2500
            metrics["word_count"] = wc
            score += max(0, 1 - abs(wc - optimal) / optimal) * 30
        else:
            optimal = 4000
            metrics["word_count"] = wc
            score += max(0, 1 - abs(wc - optimal) / optimal) * 30

        # Title quality
        title = article.get("title", "")
        title_score = 0
        if 30 <= len(title) <= 80:
            title_score += 10
        if any(c.isdigit() for c in title):
            title_score += 5
        emotion_words = ["bí mật", "thật sự", "không thể", "tuyệt vời", "kinh hoàng", "đáng sợ"]
        if any(w in title.lower() for w in emotion_words):
            title_score += 5
        metrics["title_score"] = title_score
        score += title_score

        # Structure score
        content = article.get("content", "")
        structure_score = 0
        if "## " in content:
            structure_score += 5
        if "### " in content:
            structure_score += 3
        if "- " in content or "* " in content:
            structure_score += 5
        if "```" in content:
            structure_score += 3
        metrics["structure_score"] = structure_score
        score += structure_score

        # Read time (proxy for engagement)
        rt = article.get("read_time", 0)
        if 5 <= rt <= 15:
            score += 10
        metrics["read_time"] = rt

        # Excerpt quality
        excerpt = article.get("excerpt", "")
        if 100 <= len(excerpt) <= 300:
            score += 10
        metrics["excerpt_length"] = len(excerpt)

        # Topic variety bonus
        tags = article.get("tags", [])
        metrics["tag_count"] = len(tags)
        score += min(len(tags), 5) * 2

        return round(score, 2), metrics

    def evolve_generation(self, population_size: int = 5, generation: int = None) -> dict:
        """
        Run one generation of evolution.
        1. Get current active prompt
        2. Create mutations
        3. Return population for evaluation
        """
        if generation is None:
            generation = self._get_next_generation()

        # Get current active or default prompt
        active = self.db.get_active_prompt(self.category)
        if active:
            base_prompt = active["prompt_text"]
            base_hash = active["prompt_hash"]
        else:
            base_prompt = get_default_prompt(self.category)
            base_hash = self.db.save_variant(self.category, base_prompt, generation=0)
            self.db.set_active(base_hash)

        population = []
        # Always include base
        population.append({
            "prompt": base_prompt,
            "hash": base_hash,
            "mutation": "base",
            "generation": generation,
        })

        # Create mutations
        for i in range(population_size - 1):
            new_prompt, mutation_desc = self.mutate(base_prompt, n_mutations=random.randint(1, 2))
            new_hash = self.db.save_variant(
                self.category, new_prompt,
                parent_hash=base_hash,
                mutation=mutation_desc,
                generation=generation
            )
            population.append({
                "prompt": new_prompt,
                "hash": new_hash,
                "mutation": mutation_desc,
                "generation": generation,
            })

        return {
            "generation": generation,
            "category": self.category,
            "population": population,
            "base_hash": base_hash,
        }

    def evaluate_and_select(self, generation: int) -> Optional[dict]:
        """
        Evaluate all variants in a generation and select the winner.
        Returns the winning variant.
        """
        population = self.db.get_population(self.category, generation=generation)
        if not population:
            return None

        # Score each variant by average fitness
        scored = []
        for variant in population:
            avg_score = variant.get("avg_score") or 0
            scored.append((avg_score, variant))

        scored.sort(key=lambda x: -x[0])
        best_score, best_variant = scored[0]

        # Log generation
        self.db.log_generation(
            self.category, generation, len(population),
            best_score, best_variant["prompt_hash"]
        )

        # Promote best to active if it beats previous best
        prev_active = self.db.get_active_prompt(self.category)
        prev_score = 0
        if prev_active:
            prev_fitness = self.db.get_fitness(prev_active["prompt_hash"])
            if prev_fitness:
                prev_score = sum(f["score"] for f in prev_fitness) / len(prev_fitness)

        if best_score >= prev_score:
            self.db.set_active(best_variant["prompt_hash"])
            return {
                "winner": best_variant,
                "score": best_score,
                "promoted": True,
                "population": scored,
            }
        else:
            return {
                "winner": best_variant,
                "score": best_score,
                "promoted": False,
                "reason": f"Best score {best_score} < previous {prev_score}",
                "population": scored,
            }

    def _get_next_generation(self) -> int:
        with sqlite3.connect(self.db.db_path) as conn:
            row = conn.execute(
                "SELECT MAX(generation) FROM prompt_variants WHERE category = ?",
                (self.category,)
            ).fetchone()
            return (row[0] or 0) + 1

    def get_active_prompt_text(self) -> str:
        """Get the currently active prompt for this category."""
        active = self.db.get_active_prompt(self.category)
        if active:
            return active["prompt_text"]
        return get_default_prompt(self.category)


def run_evolution_cycle(categories: List[str] = None):
    """
    Run a full evolution cycle for all categories.
    This should be called periodically (e.g., weekly) by a timer.
    """
    categories = categories or list(PROMPT_CATEGORIES.keys())
    results = []
    for category in categories:
        evo = PromptEvolution(category)
        # If we have unevaluated population, evaluate first
        current_gen = evo._get_next_generation() - 1
        if current_gen > 0:
            result = evo.evaluate_and_select(current_gen)
            if result and result.get("promoted"):
                results.append({
                    "category": category,
                    "action": "promoted",
                    "winner_hash": result["winner"]["prompt_hash"][:8],
                    "score": result["score"],
                })
        # Then create new generation
        new_gen = evo.evolve_generation(population_size=5)
        results.append({
            "category": category,
            "action": "new_generation",
            "generation": new_gen["generation"],
            "variants": len(new_gen["population"]),
        })
    return results


if __name__ == "__main__":
    # CLI test
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"

    if cmd == "status":
        db = PromptEvolutionDB()
        for cat in PROMPT_CATEGORIES:
            active = db.get_active_prompt(cat)
            pop = db.get_population(cat, limit=3)
            print(f"\n=== {cat} ===")
            if active:
                print(f"Active: {active['prompt_hash'][:8]}... (gen {active['generation']})")
            print(f"Variants: {len(pop)}")
            for p in pop[:3]:
                score = p.get("avg_score") or "N/A"
                print(f"  {p['prompt_hash'][:8]}... score={score} gen={p['generation']}")

    elif cmd == "evolve":
        cat = sys.argv[2] if len(sys.argv) > 2 else "blog_writer"
        evo = PromptEvolution(cat)
        result = evo.evolve_generation()
        print(f"Generation {result['generation']} created with {len(result['population'])} variants")
        for p in result["population"]:
            print(f"  {p['hash'][:8]}: {p['mutation'][:60]}...")

    elif cmd == "evaluate":
        cat = sys.argv[2] if len(sys.argv) > 2 else "blog_writer"
        gen = int(sys.argv[3]) if len(sys.argv) > 3 else None
        evo = PromptEvolution(cat)
        result = evo.evaluate_and_select(gen)
        if result:
            print(f"Winner: {result['winner']['prompt_hash'][:8]}... score={result['score']}")
            print(f"Promoted: {result['promoted']}")
            if not result["promoted"]:
                print(f"Reason: {result['reason']}")