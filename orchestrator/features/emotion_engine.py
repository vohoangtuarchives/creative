#!/usr/bin/env python3
"""
#11 Emotion Engine - Analyzes and adjusts content sentiment/tone.
"""
import re

class EmotionEngine:
    """Analyzes text sentiment and suggests tone adjustments."""

    VIETNAMESE_SENTIMENT_WORDS = {
        "positive": ["vui", "hạnh phúc", "tuyệt vờ", "tốt", "đẹp", "yêu", "thích", "tự hào", "phấn khởi", "hào hứng"],
        "negative": ["buồn", "tức giận", "sợ", "lo lắng", "tuyệt vọng", "đau", "thất vọng", "giận dữ", "kinh hãi"],
        "intense": ["chết", "máu", "giết", "đánh", "quỷ", "địa ngục", "hủy diệt", "tàn bạo", "đau đớn"],
    }

    def analyze(self, text: str) -> dict:
        text_lower = text.lower()
        scores = {"positive": 0, "negative": 0, "intense": 0, "neutral": 0}

        for category, words in self.VIETNAMESE_SENTIMENT_WORDS.items():
            for word in words:
                scores[category] += len(re.findall(rf'\b{word}', text_lower))

        total = sum(scores.values()) or 1
        dominant = max(scores, key=scores.get)

        return {
            "dominant_tone": dominant,
            "scores": scores,
            "positive_ratio": round(scores["positive"] / total, 2),
            "negative_ratio": round(scores["negative"] / total, 2),
            "intensity": min(1.0, scores["intense"] / max(len(text.split()) / 100, 1)),
            "word_count": len(text.split()),
        }

    def should_adjust(self, analysis: dict, target_tone: str = "balanced") -> tuple[bool, str]:
        """Check if content tone deviates from target."""
        if target_tone == "balanced":
            pos = analysis["positive_ratio"]
            neg = analysis["negative_ratio"]
            if abs(pos - neg) > 0.3:
                return True, f"Tone imbalance: pos={pos}, neg={neg}"
            return False, "Tone balanced"

        if target_tone == "dark" and analysis["dominant_tone"] == "positive":
            return True, "Too positive for dark tone target"

        if target_tone == "uplifting" and analysis["dominant_tone"] == "negative":
            return True, "Too negative for uplifting tone target"

        return False, "Tone matches target"

    def adjust_prompt(self, base_prompt: str, target_tone: str) -> str:
        tone_instructions = {
            "dark": "Viết với giọng điệu u ám, căng thẳng, thế giới đầy nguy hiểm.",
            "uplifting": "Viết với giọng điệu lạc quan, truyền cảm hứng, hy vọng.",
            "balanced": "Viết với giọng điệu cân bằng, cả tích cực lẫn tiêu cực.",
            "intense": "Viết với giọng điệu kịch tính, cao trào, không khoan nhượng.",
        }
        instruction = tone_instructions.get(target_tone, tone_instructions["balanced"])
        return f"{instruction}\n\n{base_prompt}"
