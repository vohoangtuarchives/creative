#!/usr/bin/env python3
"""
#1 Multi-novel Universe - Cross-story references and shared lore.
"""
import json
from pathlib import Path


class MultiNovelManager:
    """Manages multiple novels in a shared universe."""

    def __init__(self, novels_dir: str = None):
        if novels_dir is None:
            from config import CONTENT_DIR
            novels_dir = str(CONTENT_DIR / "novels")
        self.novels_dir = Path(novels_dir)

    def list_novels(self) -> list[dict]:
        """List all novels with metadata."""
        novels = []
        if not self.novels_dir.exists():
            return novels
        for d in self.novels_dir.iterdir():
            if d.is_dir():
                bible = d / "story_bible.json"
                if bible.exists():
                    data = json.loads(bible.read_text())
                    novels.append({
                        "slug": d.name,
                        "title": data["meta"]["title"],
                        "genre": data["meta"]["genre"],
                        "chapters": data["meta"]["chapters_written"],
                        "shared_universe": data["meta"].get("shared_universe", False),
                    })
        return novels

    def find_crossovers(self) -> list[dict]:
        """Find potential crossover points between novels."""
        novels = self.list_novels()
        crossovers = []

        for i, n1 in enumerate(novels):
            for n2 in novels[i + 1:]:
                shared_genres = set(n1["genre"]) & set(n2["genre"])
                if shared_genres and n1.get("shared_universe") and n2.get("shared_universe"):
                    crossovers.append({
                        "novel_1": n1["slug"],
                        "novel_2": n2["slug"],
                        "shared_genres": list(shared_genres),
                        "type": "same_universe",
                    })
        return crossovers

    def generate_crossover_idea(self, novel_1: str, novel_2: str, llm_client) -> str:
        """Generate a crossover chapter idea."""
        prompt = f"""Viết ý tưởng cho một chương crossover giữa 2 truyện trong cùng vũ trụ.

Truyện 1: {novel_1}
Truyện 2: {novel_2}

Ý tưởng cần có:
- Nhân vật nào gặp nhau?
- Hoàn cảnh gặp gỡ?
- Xung đột hoặc hợp tác gì?
- Hậu quả cho cả 2 truyện?

Viết 1 đoạn ngắn 150-200 chữ.
"""
        return llm_client.generate(prompt, temperature=0.9)
