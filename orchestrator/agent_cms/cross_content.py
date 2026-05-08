#!/usr/bin/env python3
"""
Cross-content Intelligence - Allows blog and novel agents to share insights.
Blog writers can read novel storylines for thematic articles.
Novel plotters can read blog trends for cultural inspiration.
"""
import json
import logging
from datetime import datetime
from typing import List, Dict

from agent_cms.content_registry import ContentRegistry
from agent_cms.shared_memory import SharedMemory

logger = logging.getLogger("agent_cms.cross_content")


class CrossContentIntelligence:
    """Bridges blog and novel content for mutual inspiration."""

    def __init__(self):
        self.registry = ContentRegistry()
        self.memory = SharedMemory()

    # --- Blog → Novel insights ---
    def get_blog_themes_for_novel(self, limit: int = 5) -> List[dict]:
        """Extract themes from recent blog articles that could inspire novel plot."""
        articles = self.registry.find(content_type="article", status="published", limit=limit)
        themes = []
        for art in articles:
            meta = json.loads(art.get("metadata_json", "{}"))
            themes.append({
                "title": art["title"],
                "topic": meta.get("topic", ""),
                "tags": meta.get("tags", []),
                "url": art["url_path"],
                "word_count": art["word_count"],
            })
        return themes

    def get_blog_trending_topics(self, days: int = 7) -> List[str]:
        """Get frequently appearing topics/tags from recent articles."""
        articles = self.registry.find(content_type="article", status="published", limit=100)
        tag_counts = {}
        for art in articles:
            meta = json.loads(art.get("metadata_json", "{}"))
            for tag in meta.get("tags", []):
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
        return sorted(tag_counts, key=tag_counts.get, reverse=True)[:10]

    # --- Novel → Blog insights ---
    def get_novel_summary_for_blog(self, novel_slug: str = "default") -> dict:
        """Get novel summary that a blog writer can reference."""
        from story_bible import StoryBible
        from config import CONTENT_DIR
        bible = StoryBible(str(CONTENT_DIR / "novels" / novel_slug))
        return {
            "title": bible.bible["meta"]["title"],
            "genre": bible.bible["meta"]["genre"],
            "synopsis": bible.bible["plot_outline"]["synopsis"][:500],
            "world": bible.bible["world_setting"]["overview"][:300],
            "power_system": bible.bible["power_system"]["name"],
            "main_characters": [c["name"] for c in bible.bible["characters"][:3]],
            "chapters_written": bible.bible["meta"]["chapters_written"],
        }

    def get_latest_chapter_summary(self, novel_slug: str = "default") -> str:
        """Get recap of latest chapter for blog writers to reference."""
        recaps = self.registry.find(content_type="novel_chapter", limit=1)
        if recaps:
            return recaps[0].get("title", "")
        return ""

    # --- Cross-content suggestions ---
    def suggest_blog_topics_from_novel(self, novel_slug: str = "default") -> List[str]:
        """Suggest blog article topics based on novel content."""
        novel = self.get_novel_summary_for_blog(novel_slug)
        suggestions = [
            f"Phân tích thế giới '{novel['title']}': {novel['genre'][0] if novel['genre'] else 'mạt thế'} có thật không?",
            f"Hệ thống tu luyện trong tiểu thuyết: Từ {novel['power_system']} đến khoa học thực tế",
            f"Tâm lý sinh tồn: Bài học từ nhân vật {novel['main_characters'][0] if novel['main_characters'] else 'chính'}",
            f"Văn hóa mạng Trung Quốc: Tại sao thể loại {novel['genre'][0] if novel['genre'] else 'mạt thế'} lại hot?",
            f"So sánh thế giới mạt thế trong văn học và đợi thực",
        ]
        return suggestions

    def suggest_novel_angles_from_blog(self) -> List[str]:
        """Suggest novel plot angles based on blog trends."""
        trends = self.get_blog_trending_topics()
        if not trends:
            return []

        suggestions = []
        for trend in trends[:3]:
            suggestions.append(f"Đưa chủ đề '{trend}' vào cốt truyện mạt thế")
        return suggestions

    # --- Shared inspiration store ---
    def store_inspiration(self, source: str, target: str, idea: str):
        """Store a cross-content inspiration idea."""
        inspirations = self.memory.get("context", "cross_inspirations", default=[])
        inspirations.append({
            "source": source,
            "target": target,
            "idea": idea,
            "timestamp": datetime.now().isoformat(),
        })
        # Keep last 50
        inspirations = inspirations[-50:]
        self.memory.set("context", "cross_inspirations", inspirations, ttl=604800)  # 7 days

    def get_inspirations(self, limit: int = 20) -> List[dict]:
        """Get recent cross-content inspirations."""
        return self.memory.get("context", "cross_inspirations", default=[])[-limit:]
