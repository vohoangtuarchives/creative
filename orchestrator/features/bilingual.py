#!/usr/bin/env python3
"""
#5 Bilingual Content - Auto-translate articles and chapters to English.
"""
import json
import re
from pathlib import Path
from config import CONTENT_DIR, OUTPUT_DIR
from utils import safe_extract_json


class BilingualAgent:
    """Translates Vietnamese content to English using LLM."""

    def __init__(self, llm_client):
        self.llm = llm_client

    def translate_article(self, article: dict) -> dict:
        """Translate an article to English."""
        prompt = f"""Translate the following Vietnamese article to natural, engaging English.
Keep the tone, style, and formatting. Do not translate proper names.

Title: {article['title']}
Excerpt: {article.get('excerpt', '')}
Content:
{article.get('content', article.get('body', ''))[:3000]}

Return JSON with keys: title_en, excerpt_en, content_en
"""
        result = self.llm.generate_fast(prompt, temperature=0.3)
        data = safe_extract_json(result)
        if not data or not isinstance(data, dict):
            data = {"title_en": article['title'], "excerpt_en": "", "content_en": result}
        return data

    def translate_chapter(self, chapter: dict) -> dict:
        """Translate a novel chapter to English."""
        prompt = f"""Translate this Vietnamese webnovel chapter to English.
Maintain dramatic tone, action descriptions, and dialogue style.

Title: {chapter['title']}
Content (first 3000 chars):
{chapter['content'][:3000]}

Return JSON: title_en, content_en
"""
        result = self.llm.generate_fast(prompt, temperature=0.3)
        data = safe_extract_json(result)
        if not data or not isinstance(data, dict):
            data = {"title_en": chapter['title'], "content_en": result}
        return data

    def build_english_page(self, slug: str, en_data: dict, original: dict, is_novel: bool = False):
        """Create English HTML page."""
        en_slug = f"{slug}-en"
        if is_novel:
            path = OUTPUT_DIR / "novel" / en_slug
            path.mkdir(parents=True, exist_ok=True)
            filepath = path / "index.html"
        else:
            filepath = OUTPUT_DIR / f"{en_slug}.html"

        html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="canonical" href="/{slug}.html">
<title>{en_data.get('title_en', original['title'])} - Creative House</title>
<style>body{{font-family:Georgia,serif;max-width:700px;margin:0 auto;padding:2rem;line-height:1.8;background:#0f0f1a;color:#e0e0f0}}
h1{{color:#e94560}}.lang-switch{{text-align:right;margin-bottom:1rem}}
.lang-switch a{{color:#ff6b81;text-decoration:none}}</style>
</head>
<body>
<div class="lang-switch"><a href="/{slug}.html">🇻🇳 Tiếng Việt</a></div>
<h1>{en_data.get('title_en', original['title'])}</h1>
<p><em>{en_data.get('excerpt_en', '')}</em></p>
<hr>
{''.join(f'<p>{line}</p>' for line in en_data.get('content_en', '').splitlines() if line.strip())}
</body></html>"""
        filepath.write_text(html, encoding="utf-8")
        return str(filepath)
