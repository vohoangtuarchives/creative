#!/usr/bin/env python3
"""
#14 Multi-modal Agent - Decides and generates text + image + audio + video.
"""
from pathlib import Path


class MultiModalAgent:
    """Unified media agent that decides which modalities to produce."""

    MODALITY_RULES = {
        "article": ["text", "thumbnail"],
        "novel_chapter": ["text", "audio", "visual"],
        "character_diary": ["text", "audio"],
        "blog_short": ["text", "short_video"],
    }

    def __init__(self, llm_client):
        self.llm = llm_client
        self.text_agent = llm_client

    def decide_modalities(self, content_type: str, word_count: int) -> list[str]:
        """Decide which media formats to generate."""
        base = self.MODALITY_RULES.get(content_type, ["text"])

        # Adjust based on content length
        if word_count > 3000 and "audio" not in base:
            base.append("audio")
        if word_count > 5000 and "visual" not in base:
            base.append("visual")

        return base

    def generate_all(self, content: dict, content_type: str) -> dict:
        """Generate all decided modalities."""
        modalities = self.decide_modalities(content_type, content.get("word_count", 0))
        results = {"modalities": modalities, "files": {}}

        if "audio" in modalities:
            from features.media_generators import PodcastGenerator
            gen = PodcastGenerator()
            audio = gen.generate(content.get("title", ""), content.get("content", ""))
            if audio:
                results["files"]["audio"] = str(audio)

        if "visual" in modalities:
            from features.media_generators import VisualNovelGenerator
            gen = VisualNovelGenerator()
            images = gen.generate_for_chapter(content, content.get("chapter_number", 1))
            results["files"]["images"] = [str(i) for i in images if i]

        if "short_video" in modalities:
            from features.media_generators import YouTubeShortsGenerator
            gen = YouTubeShortsGenerator()
            videos = gen.generate_from_chapter(content, content.get("chapter_number", 1))
            results["files"]["shorts"] = [str(v) for v in videos if v]

        return results
