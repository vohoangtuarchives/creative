#!/usr/bin/env python3
"""
#17 SEO Auto-optimization - Analyzes and improves title/meta for better search ranking.
"""
import json
import re
from pathlib import Path
from datetime import datetime


class SEOAgent:
    """Automated SEO optimization for articles and chapters."""

    def __init__(self, llm_client):
        self.llm = llm_client

    def analyze_title(self, title: str, content: str) -> dict:
        """Score title quality."""
        score = 0
        issues = []

        # Length check
        if 30 <= len(title) <= 60:
            score += 30
        else:
            issues.append(f"Title length {len(title)} not optimal (30-60 chars)")

        # Keyword in title
        words = content.lower().split()
        word_freq = {}
        for w in words:
            word_freq[w] = word_freq.get(w, 0) + 1
        top_words = sorted(word_freq, key=word_freq.get, reverse=True)[:10]

        has_keyword = any(w in title.lower() for w in top_words[:3])
        if has_keyword:
            score += 25
        else:
            issues.append("Top keyword not in title")

        # Has number or question
        if re.search(r'\d', title):
            score += 15
        if '?' in title or '?' in title:
            score += 10

        # Emotional trigger words
        triggers = ["bí mật", "thật sự", "tại sao", "làm thế nào", "không thể", "sốc"]
        if any(t in title.lower() for t in triggers):
            score += 20

        return {"score": score, "issues": issues, "grade": "A" if score >= 80 else "B" if score >= 60 else "C"}

    def generate_meta_description(self, title: str, content: str, excerpt: str = "") -> str:
        """Generate optimized meta description."""
        prompt = f"""Viết meta description SEO (150-160 ký tự) cho bài viết:
Title: {title}
Excerpt: {excerpt[:300]}

Yêu cầu:
- Chứa từ khóa chính
- Có call-to-action ngầm
- Không dùng dấu ngoặc kép
"""
        desc = self.llm.generate_fast(prompt, temperature=0.3).strip()
        return desc[:160]

    def generate_alt_titles(self, title: str, content: str) -> list[str]:
        """Generate 3 A/B test title variants."""
        prompt = f"""Viết 3 tiêu đề thay thế cho bài viết:
Tiêu đề gốc: {title}

Yêu cầu mỗi tiêu đề:
1. Dạng câu hỏi
2. Dạng listicle (số + lợi ích)
3. Dạng gây tò mò (bí mật/sự thật)

Trả về mỗi tiêu đề trên 1 dòng, không đánh số.
"""
        result = self.llm.generate_fast(prompt, temperature=0.7)
        variants = [line.strip() for line in result.split("\n") if line.strip() and len(line) > 10]
        return variants[:3]

    def optimize_page(self, html_path: Path, article: dict) -> dict:
        """Analyze and suggest optimizations for an HTML page."""
        html = html_path.read_text(encoding="utf-8")

        # Current title
        title_match = re.search(r'<title>(.*?)</title>', html)
        current_title = title_match.group(1) if title_match else ""

        # Current meta desc
        desc_match = re.search(r'<meta[^>]*name="description"[^>]*content="([^"]*)"', html)
        current_desc = desc_match.group(1) if desc_match else ""

        analysis = self.analyze_title(current_title, article.get("content", ""))
        new_desc = self.generate_meta_description(current_title, article.get("content", ""), article.get("excerpt", ""))
        alt_titles = self.generate_alt_titles(current_title, article.get("content", ""))

        return {
            "current_title": current_title,
            "current_desc": current_desc,
            "title_analysis": analysis,
            "suggested_description": new_desc,
            "alt_titles": alt_titles,
        }
