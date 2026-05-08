#!/usr/bin/env python3
"""
#13 RAG Engine - Retrieval Augmented Generation for factual content.
"""
import json
import requests
from datetime import datetime
from pathlib import Path


class RAGEngine:
    """Simple RAG using Wikipedia + news APIs + local knowledge base."""

    def __init__(self, kb_dir: str = None):
        if kb_dir is None:
            from config import BASE_DIR
            kb_dir = str(BASE_DIR / "knowledge")
        self.kb_dir = Path(kb_dir)
        self.kb_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.kb_dir / "cache.json"
        self.cache = json.loads(self.cache_file.read_text()) if self.cache_file.exists() else {}

    def _save_cache(self):
        self.cache_file.write_text(json.dumps(self.cache, ensure_ascii=False, indent=2))

    def query_wikipedia(self, topic: str, lang: str = "vi") -> str:
        """Query Wikipedia for a topic summary."""
        cache_key = f"wiki:{lang}:{topic.lower()}"
        if cache_key in self.cache:
            return self.cache[cache_key]

        try:
            url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{topic.replace(' ', '_')}"
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                extract = data.get("extract", "")
                self.cache[cache_key] = extract
                self._save_cache()
                return extract
        except Exception:
            pass
        return ""

    def query_news(self, keyword: str, max_results: int = 3) -> list[dict]:
        """Query news via NewsAPI (requires API key)."""
        # Placeholder - needs NEWS_API_KEY in env
        return []

    def add_to_kb(self, topic: str, content: str, source: str = "manual"):
        """Add knowledge to local KB."""
        filepath = self.kb_dir / f"{topic.replace(' ', '_')}.txt"
        filepath.write_text(f"SOURCE: {source}\nDATE: {datetime.now().isoformat()}\n\n{content}", encoding="utf-8")

    def retrieve(self, query: str, max_results: int = 3) -> str:
        """Retrieve relevant knowledge for a query."""
        results = []

        # Try Wikipedia
        wiki = self.query_wikipedia(query)
        if wiki:
            results.append(f"[Wikipedia] {wiki[:500]}")

        # Try local KB files
        for f in self.kb_dir.glob("*.txt"):
            content = f.read_text(encoding="utf-8")
            if query.lower() in content.lower():
                results.append(f"[Local KB: {f.stem}] {content[:500]}")
            if len(results) >= max_results:
                break

        return "\n\n".join(results) if results else ""

    def augment_prompt(self, base_prompt: str, query: str) -> str:
        """Add retrieved context to prompt."""
        context = self.retrieve(query)
        if context:
            return f"""Dựa trên thông tin sau đây:
{context}

---

{base_prompt}"""
        return base_prompt
