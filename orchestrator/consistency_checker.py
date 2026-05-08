#!/usr/bin/env python3
"""
Character Consistency Checker — LLM-as-a-Judge for novel quality.
Runs AFTER chapter is written. Checks:
1. Character behavior matches defined traits
2. No contradictions with previous chapters
3. World rules respected
"""
import json
from vector_store import NovelVectorStore


SYSTEM_PROMPT = """Bạn là một biên tập viên chuyên nghiệp, nhiệm vụ kiểm tra TÍNH NHẤT QUÁN của chương truyện.

Chấm điểm từng tiêu chí (1-10):
1. CHARACTER_CONSISTENCY: Nhân vật có hành động/suy nghĩ đúng với tính cách đã định nghĩa không?
2. PLOT_CONTINUITY: Có mâu thuẫn gì với các chương trước không?
3. WORLD_RULES: Có vi phạm quy tắc thế giới đã thiết lập không?
4. EMOTIONAL_COHERENCE: Cảm xúc nhân vật có hợp lý trong bối cảnh không?

Trả về JSON với format:
{
  "character_consistency": 8,
  "plot_continuity": 7,
  "world_rules": 9,
  "emotional_coherence": 8,
  "total_score": 32,
  "issues": ["Mô tả vấn đề 1", "Mô tả vấn đề 2"],
  "rewrite_needed": false
}

rewrite_needed = true nếu total_score < 28.
"""


class ConsistencyChecker:
    """Checks chapter consistency against bible and previous chapters."""

    def __init__(self, llm_client):
        self.llm = llm_client
        self.vector_store = NovelVectorStore()

    def check(self, novel_slug: str, chapter_num: int, chapter_content: str, bible: dict) -> dict:
        """Run consistency check. Returns score dict."""
        # Retrieve related context
        related_chapters = self.vector_store.retrieve_chapters(
            novel_slug, chapter_content[:200], top_k=3
        )
        related_bible = self.vector_store.retrieve_bible(
            novel_slug, chapter_content[:200], top_k=3
        )

        # Build context prompt
        prev_summaries = "\n".join([
            f"- Ch.{r['chapter_number']}: {r['preview'][:200]}"
            for r in related_chapters
        ])
        bible_context = "\n".join([
            f"- [{r['entry_type']}] {r['name']}: {r['content'][:300]}"
            for r in related_bible
        ])

        characters = bible.get("characters", [])
        char_profiles = "\n".join([
            f"- {c.get('name', '')}: {c.get('description', '')[:200]}, tính cách: {c.get('traits', [])}"
            for c in characters[:5]
        ])

        prompt = f"""=== CHƯƠNG CẦN KIỂM TRA ===
Chương {chapter_num} (đoạn đầu):
{chapter_content[:1500]}

=== NHÂN VẬT TRONG BIBLE ===
{char_profiles}

=== CHƯƠNG LIÊN QUAN (RAG retrieve) ===
{prev_summaries}

=== BIBLE ENTRIES LIÊN QUAN ===
{bible_context}

Hãy chấm điểm và trả về JSON theo format đã hướng dẫn."""

        result = self.llm.generate(
            prompt,
            system=SYSTEM_PROMPT,
            temperature=0.2,
            max_tokens=800,
        )

        # Parse JSON
        try:
            # Find JSON in response
            start = result.find("{")
            end = result.rfind("}")
            if start >= 0 and end > start:
                score_data = json.loads(result[start:end+1])
            else:
                score_data = {"total_score": 30, "rewrite_needed": False, "issues": ["Parse error"]}
        except Exception:
            score_data = {"total_score": 30, "rewrite_needed": False, "issues": ["Parse error"]}

        return score_data
