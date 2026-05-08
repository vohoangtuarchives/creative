#!/usr/bin/env python3
"""
Internal Linking AI — Auto-add internal links between related articles.
Scans all content, finds keyword overlaps, injects links.
"""
import json
import re
from pathlib import Path
from collections import defaultdict
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

CONTENT_DIR = CONTENT_DIR
OUTPUT_DIR = Path("/var/www/creative-house")


class InternalLinker:
    """Finds and injects internal links between articles."""

    def __init__(self):
        self.articles = []
        self.index = defaultdict(list)  # word -> list of article slugs

    def load_articles(self):
        """Load all published articles."""
        self.articles = []
        for f in sorted(CONTENT_DIR.glob("*.json")):
            with open(f, "r", encoding="utf-8") as fp:
                article = json.load(fp)
            article["_file"] = f
            self.articles.append(article)

    def build_index(self):
        """Build inverted index of keywords from titles and tags."""
        self.index = defaultdict(list)
        for art in self.articles:
            slug = art.get("slug", "")
            words = self._extract_keywords(art.get("title", "") + " " + " ".join(art.get("tags", [])))
            for w in words:
                if len(w) >= 4 and slug not in self.index[w]:
                    self.index[w].append(slug)

    def _extract_keywords(self, text: str) -> set:
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        words = set(text.split())
        # Filter out common stop words
        stops = {"và", "củ", "các", "những", "là", "để", "cho", "một", "có", "được", "trong", "vớ", "với", "the", "and", "for"}
        return words - stops

    def find_links(self, article: dict, max_links: int = 3) -> list:
        """Find best internal links for a given article."""
        slug = article.get("slug", "")
        words = self._extract_keywords(article.get("content", ""))
        candidates = defaultdict(int)

        for w in words:
            for target_slug in self.index.get(w, []):
                if target_slug != slug:
                    candidates[target_slug] += 1

        # Sort by relevance score
        sorted_candidates = sorted(candidates.items(), key=lambda x: x[1], reverse=True)
        return sorted_candidates[:max_links]

    def inject_links(self, article: dict, links: list) -> str:
        """Add 'Đọc thêm' section at end of article content."""
        if not links:
            return article.get("content", "")

        content = article.get("content", "")
        # Find target article titles
        link_section = "\n\n---\n\n**Đọc thêm:**\n\n"
        for target_slug, score in links:
            target = next((a for a in self.articles if a.get("slug") == target_slug), None)
            if target:
                link_section += f"- [{target['title']}](/{target_slug}.html)\n"

        return content + link_section

    def process_all(self):
        """Process all articles and add internal links."""
        self.load_articles()
        self.build_index()
        updated = 0

        for art in self.articles:
            links = self.find_links(art)
            if links:
                new_content = self.inject_links(art, links)
                art["content"] = new_content
                # Save back
                with open(art["_file"], "w", encoding="utf-8") as f:
                    json.dump({k: v for k, v in art.items() if not k.startswith("_")}, f, ensure_ascii=False, indent=2)
                updated += 1

        print(f"[LINKER] Updated {updated}/{len(self.articles)} articles with internal links")
        return updated


if __name__ == "__main__":
    linker = InternalLinker()
    linker.process_all()