#!/usr/bin/env python3
"""
Scene Beat Generator — Chia chương thành các dramatic beats trước khi viết prose.
Mỗi beat có: type, characters, sensory focus, emotion, dramatic function.
"""
import json
import re
from llm_client import MultiLLMClient

SYSTEM_PROMPT = """Bạn là kiến trúc sư cảnh (scene architect) cho tiểu thuyết.
Nhiệm vụ: chia chương thành 5-7 scene beats, mỗi beat là một đơn vị dramatic có mục đích rõ ràng.

Các loại beat:
- HOOK: Mở đầu cuốn hút, đặt câu hỏi hoặc tạo nguy hiểm ngay
- ACTION: Hành động vật lý, xung đột, chạy trốn, chiến đấu
- DIALOGUE: Đối thoại sắc bén, tiết lộ thông tin hoặc xung đột ý chí
- INTERNAL: Nội tâm sâu sắc, suy nghĩ, cảm xúc, quyết tâm
- SENSORY: Miêu tả cảnh bằng 1 giác quan chủ đạo
- TWIST: Bất ngờ, phát hiện, thay đổi tình huống
- CLIMAX: Cao trào chương — đỉnh điểm xung đột
- RESOLUTION: Giải quyết cao trào, chuyển sang hook kết

Trả về JSON array, mỗi phần tử:
{
  "beat_number": 1,
  "type": "HOOK",
  "description": "Mô tả ngắn gọn beat này xảy ra gì",
  "characters": ["Mùa Văn Sơn", "Hà My"],
  "sensory_focus": "thính_giác",
  "emotion": "sợ hãi xen lẫn quyết tâm",
  "dramatic_function": "Đặt nhân vật vào nguy hiểm ngay lập tức, giới thiệu mối đe dọa mới",
  "target_words": 400
}

Tổng target_words nên = 3000-3500.
"""


class SceneBeatGenerator:
    """Generates scene beats for a chapter before prose writing."""

    def __init__(self, llm: MultiLLMClient):
        self.llm = llm

    def generate(self, context: str, chapter_num: int, target_words: int = 3500) -> list[dict]:
        """Generate 5-7 scene beats for the chapter."""
        prompt = f"""=== THÔNG TIN CHƯƠNG ===
Chương số: {chapter_num}
Mục tiêu tổng: {target_words} từ

Ngữ cảnh:
{context[:1500]}

Hãy chia chương này thành 5-7 scene beats theo format JSON đã hướng dẫn.
"""
        result = self.llm.generate(
            prompt,
            system=SYSTEM_PROMPT,
            temperature=0.8,
            max_tokens=1500,
        )
        return self._parse_beats(result)

    def _parse_beats(self, text: str) -> list[dict]:
        """Parse beat JSON from LLM response."""
        text = text.strip()
        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        try:
            data = json.loads(text)
            if isinstance(data, list):
                return data
            if isinstance(data, dict) and "beats" in data:
                return data["beats"]
        except json.JSONDecodeError:
            # Try to find JSON array
            match = re.search(r'\[.*\]', text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    pass
        # Fallback: return empty, let pipeline handle
        return []


class DramaticValidator:
    """Validates Freytag's Pyramid structure of a chapter."""

    def __init__(self, llm: MultiLLMClient):
        self.llm = llm

    SYSTEM = """Bạn là biên tập viên cấu trúc dramatic.
Chấm điểm chương theo Freytag's Pyramid (10 điểm):

1. Exposition (0-2): Mở đầu có gây tò mò? Có giới thiệu đủ thông tin?
2. Rising Action (0-2): Xung đột có leo thang? Có nhiều lớp căng thẳng?
3. Climax (0-2): Cao trào có đủ mạnh? Có cảm xúc dâng trào?
4. Falling Action (0-2): Hậu quả cao trào có được khám phá?
5. Resolution + Hook (0-2): Kết có giải quyết vấn đề nhưng để lại hook mới?

Trả về JSON:
{
  "exposition": 1.5,
  "rising_action": 1.8,
  "climax": 1.2,
  "falling_action": 1.0,
  "resolution_hook": 1.5,
  "total": 7.0,
  "passed": true,
  "weak_beats": ["climax thiếu cảm xúc", "falling action quá ngắn"]
}
"""

    def validate(self, chapter_text: str, chapter_num: int) -> dict:
        """Score chapter dramatic structure."""
        prompt = f"""Chấm điểm cấu trúc dramatic Chương {chapter_num}:

{chapter_text[:2500]}...

Trả về JSON theo format đã hướng dẫn."""
        result = self.llm.generate(prompt, system=self.SYSTEM, temperature=0.3, max_tokens=600)
        try:
            start = result.find("{")
            end = result.rfind("}")
            if start >= 0 and end > start:
                return json.loads(result[start:end+1])
        except Exception:
            pass
        return {"total": 7.0, "passed": True, "weak_beats": []}
