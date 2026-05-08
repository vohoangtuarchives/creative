#!/usr/bin/env python3
"""
Content Quality Scorer — Heuristic + AI-powered quality evaluation.
Scores: readability, seo, engagement, structure.
Auto-rewrite if score < threshold.
"""
import re
from typing import Dict, Optional


class QualityScorer:
    """Score content quality and suggest improvements."""

    def __init__(self):
        self.weights = {
            "readability": 0.25,
            "structure": 0.25,
            "engagement": 0.25,
            "seo": 0.25,
        }

    def score(self, text: str, title: str = "", meta_desc: str = "") -> Dict:
        """Return quality score 0-10 and breakdown."""
        scores = {
            "readability": self._score_readability(text),
            "structure": self._score_structure(text),
            "engagement": self._score_engagement(text),
            "seo": self._score_seo(text, title, meta_desc),
        }

        total = sum(scores[k] * self.weights[k] for k in scores)

        # Generate suggestions
        suggestions = []
        if scores["readability"] < 6:
            suggestions.append("Câu quá dài hoặc từ ngữ phức tạp — cần cắt ngắn câu, dùng từ đơn giản hơn")
        if scores["structure"] < 6:
            suggestions.append("Thiếu cấu trúc rõ ràng — thêm heading, đoạn văn ngắn hơn")
        if scores["engagement"] < 6:
            suggestions.append("Thiếu tương tác — thêm câu hỏi, kêu gọi, số liệu cụ thể")
        if scores["seo"] < 6:
            suggestions.append("SEO yếu — thêm heading H2/H3, meta description, từ khóa")

        return {
            "total": round(total, 2),
            "scores": scores,
            "suggestions": suggestions,
            "pass": total >= 7.0,
        }

    def _score_readability(self, text: str) -> float:
        sentences = re.split(r'[.!?。！？]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        if not sentences:
            return 0.0

        avg_len = sum(len(s) for s in sentences) / len(sentences)
        # Vietnamese: ideal sentence ~80-120 chars
        if avg_len <= 80:
            score = 10.0
        elif avg_len <= 120:
            score = 8.0
        elif avg_len <= 160:
            score = 6.0
        elif avg_len <= 200:
            score = 4.0
        else:
            score = 2.0

        # Paragraph length
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        if paragraphs:
            avg_para = sum(len(p) for p in paragraphs) / len(paragraphs)
            if avg_para > 800:
                score -= 1.5
            elif avg_para > 500:
                score -= 0.5

        return max(0.0, min(10.0, score))

    def _score_structure(self, text: str) -> float:
        # Check for headings
        h2_count = len(re.findall(r'^##\s+', text, re.MULTILINE))
        h3_count = len(re.findall(r'^###\s+', text, re.MULTILINE))
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

        score = 5.0
        if h2_count >= 3:
            score += 2.0
        elif h2_count >= 1:
            score += 1.0

        if h3_count >= 2:
            score += 1.5

        if len(paragraphs) >= 8:
            score += 1.0
        elif len(paragraphs) >= 5:
            score += 0.5

        # Penalty if single giant block
        if paragraphs and max(len(p) for p in paragraphs) > 1500:
            score -= 2.0

        return max(0.0, min(10.0, score))

    def _score_engagement(self, text: str) -> float:
        score = 5.0

        # Questions
        questions = len(re.findall(r'[?？]', text))
        if questions >= 3:
            score += 1.5
        elif questions >= 1:
            score += 0.5

        # Numbers / statistics
        numbers = len(re.findall(r'\d+[%\w]*', text))
        if numbers >= 5:
            score += 1.5
        elif numbers >= 2:
            score += 0.5

        # Direct address (you, reader)
        direct = len(re.findall(r'\b(bạn|anh chị|độc giả|mọi ngườ)\b', text, re.IGNORECASE))
        if direct >= 3:
            score += 1.0

        # Call to action
        cta = len(re.findall(r'\b(hãy|đừng|thử|chia sẻ|để lại|bình luận|theo dõi)\b', text, re.IGNORECASE))
        if cta >= 2:
            score += 1.0

        return max(0.0, min(10.0, score))

    def _score_seo(self, text: str, title: str, meta_desc: str) -> float:
        score = 5.0

        # Has title
        if title and len(title) >= 10:
            score += 1.0

        # Has meta description
        if meta_desc and 50 <= len(meta_desc) <= 160:
            score += 1.5
        elif meta_desc:
            score += 0.5

        # Has headings
        h_count = len(re.findall(r'^#{1,3}\s+', text, re.MULTILINE))
        if h_count >= 3:
            score += 1.5
        elif h_count >= 1:
            score += 0.5

        # Content length
        char_count = len(text)
        if char_count >= 2000:
            score += 1.0
        elif char_count >= 1000:
            score += 0.5

        return max(0.0, min(10.0, score))


def main():
    """CLI test."""
    scorer = QualityScorer()
    sample = """# Tiêu đề bài viết

Đây là một đoạn văn rất dài không có dấu xuống dòng và không có cấu trúc rõ ràng, khiến ngườ đọc khó theo dõi nội dung và dễ bị mất tập trung khi đọc quá nhiều thông tin trong một đoạn văn duy nhất mà không được chia nhỏ thành các ý riêng biệt."""

    result = scorer.score(sample, title="Tiêu đề", meta_desc="")
    print(f"Total: {result['total']}/10")
    print(f"Breakdown: {result['scores']}")
    print(f"Pass: {result['pass']}")
    for s in result['suggestions']:
        print(f"  - {s}")


if __name__ == "__main__":
    main()
