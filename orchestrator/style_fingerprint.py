#!/usr/bin/env python3
"""
Style Fingerprint — Định nghĩa và kiểm soát phong cách văn của bộ truyện.
Lưu trữ style rules + anti-repetition cache.
"""
import json
import re
from pathlib import Path
from typing import List, Dict, Set

STYLE_RULES = {
    "sentence_rhythm": "short_long_alternate",
    "metaphor_density": 3,  # per 1000 words
    "repetition_window": 200,
    "opening_variety": 10,
    "show_dont_tell": True,
    "vietnamese_voice": "raw_chân_thực",
    "dialogue_tags_required": [
        "quát", "gằn", "thì thầm", "rít", "thở dài", "cưỡng lại",
        "lẩm bẩm", "gầm", "lạnh giọng", "cưỡng nín"
    ],
    "sensory_rotation": ["thị_giác", "thính_giác", "khứu_giác", "vị_giác", "xúc_giác"],
    "forbidden_openings": [  # lưu động, cập nhật từ chương gần nhất
        "cúi xuống", "mùa văn sơn quát", "đừng thở mạnh", "đừng ném"
    ],
    "forbidden_actions": [  # lưu động
        "ghì vai", "kéo ép sát", "chém ngang cổ", "đạp thẳng vào ngực"
    ],
}


class AntiRepetitionEngine:
    """Tracks recent chapters to prevent repetitive prose patterns."""

    CACHE_SIZE = 5

    def __init__(self, novel_dir: Path):
        self.novel_dir = Path(novel_dir)
        self.cache_file = self.novel_dir / ".style_cache.json"
        self.cache = self._load_cache()

    def _load_cache(self) -> dict:
        if self.cache_file.exists():
            return json.load(open(self.cache_file, "r", encoding="utf-8"))
        return {"openings": [], "actions": [], "sensory": [], "dialogue_patterns": []}

    def _save_cache(self):
        with open(self.cache_file, "w", encoding="utf-8") as f:
            json.dump(self.cache, f, ensure_ascii=False, indent=2)

    def _extract_opening(self, text: str) -> str:
        """Extract first sentence/dialogue line."""
        text = text.lstrip("# ").strip()
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if not lines:
            return ""
        # Skip title line
        first = lines[0]
        if first.lower().startswith("chương"):
            first = lines[1] if len(lines) > 1 else first
        return first[:60].lower()

    def _extract_actions(self, text: str) -> List[str]:
        """Extract main action beats (verb + object patterns)."""
        actions = []
        # Simple heuristic: lines with strong verbs
        strong_verbs = r"(quát|gằn|chém|đạp|rút|kéo|ghì|ép|vung|đâm|bắn|chạy|lăn|ngã|đỡ|đỡ|ném|tóm|giật)"
        for line in text.split("\n"):
            line = line.strip()
            if len(line) > 20 and re.search(strong_verbs, line, re.IGNORECASE):
                # Extract verb + next 2-3 words
                match = re.search(r"(\w+\s+\w+\s+\w+\s+\w+)", line)
                if match:
                    actions.append(match.group(1).lower())
        return actions[:5]

    def _extract_sensory(self, text: str) -> List[str]:
        """Extract sensory images (smell, sound, tactile)."""
        sensory_keywords = ["mùi", "tiếng", "âm thanh", "nóng", "lạnh", "ướt", "khô", "nhám", "mềm", "cứng"]
        images = []
        for line in text.split("\n"):
            line = line.strip()
            if any(k in line.lower() for k in sensory_keywords):
                images.append(line[:80].lower())
        return images[:5]

    def add_chapter(self, chapter_text: str):
        """Add a chapter to the anti-repetition cache."""
        opening = self._extract_opening(chapter_text)
        actions = self._extract_actions(chapter_text)
        sensory = self._extract_sensory(chapter_text)

        self.cache["openings"] = ([opening] + self.cache["openings"])[:self.CACHE_SIZE]
        self.cache["actions"] = (actions + self.cache["actions"])[:self.CACHE_SIZE]
        self.cache["sensory"] = (sensory + self.cache["sensory"])[:self.CACHE_SIZE]
        self._save_cache()

    def get_forbidden_list(self) -> Dict[str, List[str]]:
        """Get list of elements to avoid repeating."""
        return {
            "openings": self.cache.get("openings", []),
            "actions": self.cache.get("actions", []),
            "sensory": self.cache.get("sensory", []),
        }

    def build_prompt_block(self) -> str:
        """Build the anti-repetition prompt block."""
        forbidden = self.get_forbidden_list()
        lines = ["\n=== KIỂM SOÁT LẶP LẠI ==="]
        if forbidden["openings"]:
            lines.append("Câu mở đầu ĐÃ DÙNG gần đây (KHÔNG lặp lại):")
            for o in forbidden["openings"]:
                lines.append(f"  - {o}")
        if forbidden["actions"]:
            lines.append("Hành động/cảnh ĐÃ DÙNG gần đây (tìm cách khác):")
            for a in forbidden["actions"][:8]:
                lines.append(f"  - {a}")
        if forbidden["sensory"]:
            lines.append("Hình ảnh giác quan ĐÃ DÙNG gần đây (dùng cảm giác khác):")
            for s in forbidden["sensory"][:5]:
                lines.append(f"  - {s[:60]}")
        lines.append("YÊU CẦU: Mở đầu bằng cách khác. Hành động phải có biến thể. Giác quan phải xoay vòng.")
        return "\n".join(lines)


class StyleFingerprint:
    """Defines the prose style for a novel."""

    def __init__(self, novel_dir: Path):
        self.novel_dir = Path(novel_dir)
        self.anti_repetition = AntiRepetitionEngine(novel_dir)
        self.rules = dict(STYLE_RULES)

    def get_system_addon(self) -> str:
        """Get style rules to append to chapter writer system prompt."""
        anti_block = self.anti_repetition.build_prompt_block()
        return f"""
{anti_block}

=== PHONG CÁCH VĂN BẮT BUỘC ===
1. Rhythm câu: Xoay vòng câu ngắn (3-7 từ) và câu dài (20-35 từ). Không viết 3 câu dài liên tiếp.
2. Metaphor: Ít nhất 3 so sánh/metaphor mỗi 1000 từ. Tránh "như" đơn điệu — dùng "tựa", "hệt", "cứ như thể".
3. Show don't tell: Không viết "anh rất sợ" → viết "tay anh run run, mồ hôi lạnh chảy dọc sống lưng".
4. Giác quan: Xoay vòng 5 giác quan, không dùng cùng một giác quan 2 lần liên tiếp.
5. Đối thoại: Đa dạng tag — {', '.join(self.rules['dialogue_tags_required'][:6])}.
6. Từ ngữ: Không lặp từ quan trọng trong 200 từ. Dùng từ đồng nghĩa.
7. Giọng văn: Raw, chân thực, không hoa mỹ, không từ Hán Việt cao sang. Viết như kể cho bạn nghe.
"""

    def add_chapter(self, chapter_text: str):
        """Update cache with new chapter."""
        self.anti_repetition.add_chapter(chapter_text)
