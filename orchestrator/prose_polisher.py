#!/usr/bin/env python3
"""
ProsePolisher — Post-editor prose enhancement agent.
Phases: vocabulary enrichment → rhythm tuning → sensory deepening.
"""
import re
from llm_client import MultiLLMClient


SYSTEM_PROMPT = """Bạn là biên tập viên văn học cấp cao, chuyên gia về văn xuôi tiếng Việt.
Nhiệm vụ: cải thiện đoạn văn được cung cấp theo 3 tiêu chí:

1. Từ vựng: Thay từ chung chung bằng từ cụ thể, giàu sắc thái. VD: "đi" → "lê bước", "nói" → "gằn".
2. Nhịp điệu: Điều chỉnh độ dài câu — xen kẽ câu ngắn (3-7 từ) và câu dài (20-35 từ). Tránh 3 câu cùng độ dài liên tiếp.
3. Hình ảnh giác quan: Bổ sung hoặc thay thế mô tả bằng chi tiết giác quan cụ thể (mùi, âm thanh, xúc giác).

QUY TẮC:
- Giữ nguyên cốt truyện, đối thoại, tên nhân vật.
- Không thêm ý tưởng mới, không thay đổi diễn biến.
- Chỉ chỉnh sửa văn phong, từ ngữ, nhịp điệu.
- Giọng văn: raw, chân thực, Tây Bắc, không hoa mỹ.

Trả về TOÀN BỘ đoạn văn đã chỉnh sửa.
"""


class ProsePolisher:
    """3-phase prose enhancement."""

    def __init__(self, llm: MultiLLMClient):
        self.llm = llm
        self.chunk_size = 3500  # chars per LLM call to keep latency low

    def _split_chunks(self, text: str) -> list[str]:
        """Split text into overlapping chunks at paragraph boundaries."""
        paragraphs = text.split("\n\n")
        chunks = []
        current = []
        current_len = 0
        for p in paragraphs:
            if current_len + len(p) > self.chunk_size and current:
                chunks.append("\n\n".join(current))
                # overlap: keep last paragraph
                current = [current[-1]] if current else []
                current_len = len(current[0]) if current else 0
            current.append(p)
            current_len += len(p)
        if current:
            chunks.append("\n\n".join(current))
        return chunks

    def _polish_chunk(self, chunk: str, phase: str) -> str:
        """Send chunk to LLM for a single polish phase."""
        prompt = f"=== ĐOẠN VĂN ===\n{chunk}\n\n=== YÊU CẦU ===\n"
        if phase == "vocabulary":
            prompt += "Thay từ chung chung bằng từ cụ thể, giàu sắc thái. Giữ nguyên cốt truyện."
        elif phase == "rhythm":
            prompt += "Điều chỉnh nhịp điệu câu: xen kẽ ngắn-dài. Tránh 3 câu cùng độ dài."
        else:  # sensory
            prompt += "Bổ sung/thay thế mô tả bằng chi tiết giác quan cụ thể (mùi, âm thanh, xúc giác)."

        result = self.llm.generate(
            prompt,
            system=SYSTEM_PROMPT,
            temperature=0.55,
            max_tokens=1800,
        )
        return result.strip()

    def polish(self, text: str, chapter_num: int) -> str:
        """Run 3-phase polish on text. Returns improved text."""
        chunks = self._split_chunks(text)
        polished_chunks = []

        for i, chunk in enumerate(chunks):
            current = chunk
            for phase in ("vocabulary", "rhythm", "sensory"):
                current = self._polish_chunk(current, phase)
            polished_chunks.append(current)

        # Simple join (overlap paragraphs handled in split)
        # Remove duplicated overlap paragraphs
        result = polished_chunks[0]
        for chunk in polished_chunks[1:]:
            # Find overlap: first paragraph of chunk
            first_para = chunk.split("\n\n")[0]
            if first_para in result:
                idx = result.rfind(first_para)
                if idx != -1:
                    result = result[:idx] + chunk
                else:
                    result += "\n\n" + chunk
            else:
                result += "\n\n" + chunk
        return result

    def medium_polish(self, text: str, chapter_num: int) -> str:
        """Single-pass polish with chunking (all 3 phases in one prompt per chunk)."""
        self.chunk_size = 5000
        chunks = self._split_chunks(text)
        polished = []
        for i, chunk in enumerate(chunks):
            prompt = f"""=== ĐOẠN VĂN ===
{chunk}

=== YÊU CẦU 3 TRONG 1 ===
1. Từ vựng: thay từ chung bằng từ cụ thể, giàu sắc thái.
2. Nhịp điệu: xen kẽ câu ngắn (3-7 từ) và câu dài (20-35 từ). Tránh 3 câu cùng độ dài.
3. Giác quan: bổ sung chi tiết mùi, âm thanh, xúc giác cụ thể.

Giữ nguyên cốt truyện, đối thoại, tên nhân vật. Không thêm ý mới.
"""
            result = self.llm.generate(
                prompt,
                system=SYSTEM_PROMPT,
                temperature=0.55,
                max_tokens=3000,
            )
            polished.append(result.strip())
        return "\n\n".join(polished)

    def quick_polish(self, text: str, chapter_num: int) -> str:
        """Single-pass polish for speed on short texts."""
        prompt = f"""=== ĐOẠN VĂN ===
{text[:4000]}

=== YÊU CẦU 3 TRONG 1 ===
1. Từ vựng: thay từ chung bằng từ cụ thể.
2. Nhịp điệu: xen kẽ câu ngắn-dài.
3. Giác quan: bổ sung chi tiết mùi/âm thanh/xúc giác.

Giữ nguyên cốt truyện và đối thoại.
"""
        result = self.llm.generate(
            prompt,
            system=SYSTEM_PROMPT,
            temperature=0.55,
            max_tokens=2500,
        )
        return result.strip()
