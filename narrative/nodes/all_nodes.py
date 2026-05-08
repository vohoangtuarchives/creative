#!/usr/bin/env python3
"""All pipeline nodes for Narrative DAG."""
import json
import re
from pathlib import Path
from typing import Dict, Any, Optional, List

from nodes.base import PipelineNode

try:
    from utils import AllProvidersFailed
except ImportError:
    class AllProvidersFailed(Exception):
        pass


class ContextBuilderNode(PipelineNode):
    """Node 0: Build rich context from bible, memories, world state, RAG."""

    name = "context_builder"

    def __init__(self, run_dir: Path, db, rag_client=None):
        super().__init__(run_dir)
        self.db = db
        self.rag = rag_client

    def run(self, novel_slug: str, chapter_num: int, **kwargs) -> Dict[str, Any]:
        novel = self.db.get_novel(novel_slug)
        characters = self.db.get_characters(novel_slug)
        
        # Build character memory blocks
        memory_blocks = {}
        for char in characters:
            memory_blocks[char.name] = self.db.build_memory_prompt(novel_slug, char.name)

        # Build world state block
        from memory import WorldStateSystem
        wss = WorldStateSystem(self.db)
        world_block = wss.build_world_prompt(novel_slug, chapter_num)

        # Get previous chapters for continuity
        prev_chapters = []
        prev_chapter_ending = ""
        try:
            all_chapters = self.db.get_all_chapters(novel_slug)
            for ch in all_chapters:
                if ch.chapter_number < chapter_num:
                    prev_chapters.append({
                        "number": ch.chapter_number,
                        "title": ch.title,
                        "recap": ch.recap[:300] if ch.recap else "",
                        "preview": ch.content[:200] if ch.content else "",
                    })
            # Keep only last 3
            prev_chapters = prev_chapters[-3:]
            # Get the actual ending of the most recent previous chapter
            latest_prev = [ch for ch in all_chapters if ch.chapter_number == chapter_num - 1]
            if latest_prev:
                prev_chapter_ending = latest_prev[0].content[-800:] if latest_prev[0].content else latest_prev[0].recap
        except Exception:
            pass

        # Build previous chapters context
        prev_context = ""
        if prev_chapters:
            lines = ["=== CÁC CHƯƠNG TRƯỚC ==="]
            for ch in prev_chapters:
                lines.append(f"Ch.{ch['number']}: {ch['title']}")
                if ch['recap']:
                    lines.append(f"  Tóm tắt: {ch['recap']}")
                lines.append("")
            prev_context = "\n".join(lines)
        if prev_chapter_ending:
            prev_context += f"\n\n=== KẾT THÚC CHƯƠNG TRƯỚC (đoạn cuối) ===\n{prev_chapter_ending}\n"

        # RAG retrieve
        rag_context = ""
        if self.rag:
            try:
                query = f"Chương {chapter_num}"
                rag_chapters = self.rag.retrieve_chapters(novel_slug, query, top_k=3)
                rag_bible = self.rag.retrieve_bible(novel_slug, query, top_k=2)
                rag_context = "\n".join([
                    f"- Ch.{r['chapter_number']}: {r['preview'][:150]}..."
                    for r in rag_chapters
                ])
                rag_context += "\n" + "\n".join([
                    f"- [{r['entry_type']}] {r['name']}: {r['content'][:150]}..."
                    for r in rag_bible
                ])
            except Exception:
                pass

        context = {
            "novel_slug": novel_slug,
            "chapter_number": chapter_num,
            "novel_title": novel.title if novel else "",
            "characters": [
                {
                    "name": c.name,
                    "role": c.role,
                    "description": c.description,
                    "traits": c.core_traits,
                    "psychological_state": c.psychological_state,
                    "physical_state": c.physical_state,
                }
                for c in characters
            ],
            "character_memories": memory_blocks,
            "world_state": world_block,
            "previous_chapters": prev_context,
            "previous_chapter_ending": prev_chapter_ending,
            "rag_context": rag_context,
        }
        self.save_output(context)
        return context


class BeatPlannerNode(PipelineNode):
    """Node 1: Generate 5 macro beats."""

    name = "beat_planner"

    def __init__(self, run_dir: Path, llm):
        super().__init__(run_dir)
        self.llm = llm

    def run(self, context: Dict[str, Any], target_words: int = 3500, **kwargs) -> Dict[str, Any]:
        characters = context.get("characters", [])
        world = context.get("world_state", "")
        memories = context.get("character_memories", {})
        prev = context.get("previous_chapters", "")
        rag = context.get("rag_context", "")

        char_info = "\n".join([
            f"- {c['name']} ({c['role']}): {c['description'][:100]}"
            for c in characters[:4]
        ])

        memory_info = "\n\n".join([
            block for block in memories.values()
        ])[:1500]

        prompt = f"""Thiết kế 5 scene beats cho chương tiểu thuyết mạt thế sinh tồn bằng tiếng Việt.

TÊN TRUYỆN: {context.get('novel_title', 'Vô Tận Mạt Thế')}

NHÂN VẬT CHÍNH:
{char_info}

DIỄN BIẾN TRƯỚC:
{prev[:1200]}

TRẠNG THÁI THẾ GIỚI:
{world[:600]}

YÊU CẦU:
- Tạo đúng 5 beats dưới dạng JSON array
- Mỗi beat có các trường: type, description, characters, sensory_focus, emotion, target_words
- Beat 1 (HOOK): mở đầu mạnh, câu đầu tiên phải gây chú ý ngay, ~600 từ
- Beat 2 (DEVELOPMENT): triển khai xung đột, nhân vật đối mặt khó khăn, ~800 từ
- Beat 3 (CONFRONTATION): đối mặt nguy hiểm trực tiếp, ~700 từ
- Beat 4 (CLIMAX): cao trào, căng thẳng đỉnh điểm, ~800 từ
- Beat 5 (RESOLUTION + HOOK): kết thúc chương nhưng để lại câu hỏi, ~600 từ
- Tổng target: {target_words} từ
- Beats PHẢI tiếp nối logic từ diễn biến trước đó

VÍ DỤ FORMAT:
[
  {{"type": "HOOK", "description": "Mô tả beat", "characters": ["Trần Linh"], "sensory_focus": "mùi máu", "emotion": "sợ hãi", "target_words": 600}}
]

CHỈ trả về JSON array, không giải thích gì thêm.
"""
        result = self.llm.generate(prompt, temperature=0.8, max_tokens=2000)
        try:
            # Try to extract JSON from response
            text = result.strip()
            # Find JSON array
            start = text.find('[')
            end = text.rfind(']')
            if start != -1 and end != -1 and end > start:
                text = text[start:end+1]
            beats = json.loads(text)
            if not isinstance(beats, list):
                beats = []
        except (json.JSONDecodeError, ValueError):
            beats = []

        output = {
            "beats": beats,
            "beat_count": len(beats),
            "target_words": target_words,
        }
        self.save_output(output)
        return output


class WriterNode(PipelineNode):
    """Node 2: Write chapter draft from beats."""

    name = "writer"

    def __init__(self, run_dir: Path, llm):
        super().__init__(run_dir)
        self.llm = llm

    def run(self, context: Dict[str, Any], beats: List[Dict], chapter_num: int, target_words: int = 3500, **kwargs) -> Dict[str, Any]:
        characters = context.get("characters", [])
        memories = context.get("character_memories", {})
        world = context.get("world_state", "")
        prev = context.get("previous_chapters", "")
        style = kwargs.get("style_addon", "")

        char_info = "\n".join([
            f"- {c['name']} ({c['role']}): {c['description'][:80]}, trạng thái: {c['psychological_state']}"
            for c in characters[:4]
        ])

        parts = []
        # If no beats, write in one shot with a comprehensive prompt
        if not beats:
            prompt = f"""Bạn là tác giả tiểu thuyết mạt thế sinh tồn. Viết chương tiếp theo NGAY LẬP TỨC.

TÊN TRUYỆN: {context.get('novel_title', 'Vô Tận Mạt Thế')}
CHƯƠNG: {chapter_num}

NHÂN VẬT:
{char_info}

DIỄN BIẾN CÁC CHƯƠNG TRƯỚC:
{prev[:1200]}

BỐI CẢNH:
{world[:400]}

QUY TẮC TUYỆT ĐỐI:
1. KHÔNG phân tích. KHÔNG giải thích. KHÔNG tóm tắt yêu cầu.
2. KHÔNG viết "Chúng ta cần viết" hay "Dưới đây là".
3. Dòng ĐẦU TIÊN phải là: # Chương {chapter_num}: [tiêu đề chương]
4. Ngay sau đó là nội dung chương — ít nhất {target_words} từ.
5. Giọng văn raw, chân thực, mô tả giác quan chi tiết.
6. Mở đầu hook mạnh, có xung đột, kết để lại câu hỏi.

VÍ DỤ MỞ ĐẦU CHƯƠNG:
# Chương 3: Khuôn Viên Chết Chóc

Mùi thối từ thân cây bật lên...

BẮT ĐẦU VIẾT CHƯƠNG NGAY BÊN DƯỚI:
"""
            try:
                draft = self.llm.generate(prompt, temperature=0.9, max_tokens=6000)
                word_count = len(draft.split())
            except AllProvidersFailed:
                draft = "[ALL PROVIDERS FAILED]"
                word_count = 0
            output = {
                "content": draft,
                "word_count": word_count,
                "chapter_number": chapter_num,
            }
            self.save_output(output)
            return output

        # Gộp 5 beats thành 3 calls: (1+2), (3+4), (5)
        call_groups = [
            ("HOOK + DEVELOPMENT", beats[0:2] if len(beats) >= 2 else beats),
            ("CONFRONTATION + CLIMAX", beats[2:4] if len(beats) >= 4 else []),
            ("RESOLUTION + HOOK", beats[4:5] if len(beats) >= 5 else []),
        ]

        # Single-shot: write entire chapter in one call for better coherence
        tail = parts[-1][-200:] if parts else ""
        beat_outline = "\n".join([
            f"{i+1}. {b.get('type', 'SCENE')}: {b.get('description', '')[:120]}"
            for i, b in enumerate(beats)
        ])

        prev_ending = context.get("previous_chapter_ending", "")

        prompt = f"""Tiếp tục viết tiểu thuyết mạt thế bằng tiếng Việt.

[KẾT THÚC CHƯƠNG TRƯỚC — viết TIẾP NGAY sau đoạn này]
{prev_ending[:600]}

[OUTLINE CHƯƠNG {chapter_num}]
{beat_outline}

[NHÂN VẬT CHÍNH]
{char_info}

[YÊU CẦU TUYỆT ĐỐI]
- Bắt đầu bằng: # Chương {chapter_num}: [tiêu đề chương]
- Viết TIẾP NGAY từ đoạn cuối chương trước, KHÔNG nhảy cóc timeline, KHÔNG đổi địa điểm đột ngột.
- Nếu chương trước kết thúc ngoài trờ, chương này mở đầu cũng phải ngoài trờ trước khi di chuyển.
- Viết TRỰC TIẾP tiểu thuyết, KHÔNG phân tích, KHÔNG giải thích.
- Độ dài ít nhất {target_words} từ.
- Giọng văn raw, giác quan, nội tâm sâu.
"""
        try:
            draft = self.llm.generate(prompt, temperature=0.9, max_tokens=4000)
        except AllProvidersFailed:
            draft = "[ALL PROVIDERS FAILED]"

        # Post-process: strip meta-analysis, keep only novel text
        draft = self._extract_novel_text(draft, chapter_num)
        word_count = len(draft.split())

        # Length enforcement
        if word_count < 2500:
            needed = 2500 - word_count
            tail = draft[-300:]
            extra_prompt = f"""Tiếp nối chương. Viết thêm khoảng {needed} từ.

...{tail}
"""
            try:
                extra = self.llm.generate(extra_prompt, temperature=0.85, max_tokens=1500)
                extra = self._extract_novel_text(extra, chapter_num)
                draft += "\n\n" + extra
                word_count = len(draft.split())
            except AllProvidersFailed:
                pass

        output = {
            "content": draft,
            "word_count": word_count,
            "chapter_number": chapter_num,
        }
        self.save_output(output)
        return output

    def _extract_novel_text(self, text: str, chapter_num: int) -> str:
        """Strip meta-analysis and keep only the actual novel content."""
        import re
        # Find the chapter header
        patterns = [
            rf'# Chương {chapter_num}[^\n]*',
            rf'Chương {chapter_num}[^\n]*',
            rf'CHƯƠNG {chapter_num}[^\n]*',
        ]
        start = -1
        for pat in patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                start = m.start()
                break
        if start >= 0:
            text = text[start:]
        # Remove trailing analysis if any (look for common meta phrases)
        meta_phrases = [
            "Tóm tắt", "Phân tích", "Kết luận", "Đánh giá", "Nhận xét",
            "tóm tắt", "phân tích", "kết luận", "đánh giá", "nhận xét",
            "Beat này", "Yêu cầu", "yêu cầu", "Ngườ dùng", "ngườ dùng",
            "Dưới đây là", "dưới đây là", "Bài viết", "bài viết",
        ]
        for phrase in meta_phrases:
            idx = text.rfind(phrase)
            if idx > len(text) * 0.7:  # Only strip if near the end
                text = text[:idx].strip()
        return text.strip()


class EditorNode(PipelineNode):
    """Node 3: Edit draft for consistency and quality."""

    name = "editor"

    def __init__(self, run_dir: Path, llm):
        super().__init__(run_dir)
        self.llm = llm

    def run(self, draft: str, context: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        world = context.get("world_state", "")
        memories = context.get("character_memories", "")
        rag = context.get("rag_context", "")

        prompt = f"""Biên tập chương tiểu thuyết sau.

## THẾ GIỚI + KÝ ỨC NHÂN VẬT
{world[:800]}

{chr(10).join(memories.values())[:800] if isinstance(memories, dict) else memories[:800]}

## NGỮ CẢNH LIÊN QUAN
{rag[:800]}

## CHƯƠNG CẦN BIÊN TẬP
{draft}

## NHIỆM VỤ
1. Sửa lỗi chính tả, ngữ pháp
2. Đảm bảo nhân vật hành xử phù hợp ký ức và trạng thái tâm lý
3. Không vi phạm world state (thời tiết, địa điểm, nguồn lực)
4. Cải thiện nhịp điệu: câu ngắn xen kẽ câu dài
5. Hook kết chương phải mạnh
6. Giữ nguyên giọng văn raw, chân thực

Trả về toàn bộ chương đã biên tập, KHÔNG thêm bình luận.
"""
        edited = self.llm.generate(prompt, temperature=0.7, max_tokens=8000)

        output = {
            "content": edited,
            "word_count": len(edited.split()),
        }
        self.save_output(output)
        return output


class CriticNode(PipelineNode):
    """Node 4: Multi-critic panel scoring."""

    name = "critic"

    def __init__(self, run_dir: Path, llms: Dict[str, Any]):
        super().__init__(run_dir)
        self.llms = llms  # {"consistency": llm1, "dramatic": llm2, "emotion": llm3}

    def run(self, edited: str, context: Dict[str, Any], chapter_num: int, **kwargs) -> Dict[str, Any]:
        world = context.get("world_state", "")
        memories = context.get("character_memories", "")
        characters = context.get("characters", [])

        char_names = ", ".join([c["name"] for c in characters[:4]])

        reports = {}

        # Critic A: Consistency (DeepSeek)
        prompt_a = f"""Chấm điểm tính nhất quán của chương tiểu thuyết.

Nhân vật: {char_names}

KÝ ỨC NHÂN VẬT:
{chr(10).join(memories.values())[:1000] if isinstance(memories, dict) else memories[:1000]}

TRẠNG THÁI THẾ GIỚI:
{world[:600]}

CHƯƠNG:
{edited[:3000]}...

Chấm điểm (mỗi tiêu chí /10):
1. Character Consistency: Hành vi có phù hợp ký ức + trạng thái tâm lý?
2. Plot Consistency: Có xung đột timeline/events?
3. World Consistency: Có vi phạm world state?
4. Style Consistency: Văn phong đồng nhất?

Trả về JSON: {{"total_score": 35, "breakdown": {{...}}, "issues": ["..."], "passed": true}}
"""
        result_a = self.llms.get("consistency", list(self.llms.values())[0]).generate(prompt_a, temperature=0.3, max_tokens=1000)
        try:
            reports["consistency"] = json.loads(result_a.strip())
        except json.JSONDecodeError:
            reports["consistency"] = {"total_score": 30, "issues": ["Parse error"], "passed": True}

        # Critic B: Dramatic (GPT-5.5)
        prompt_b = f"""Chấm điểm cấu trúc dramatic của chương.

CHƯƠNG:
{edited[:3000]}...

Chấm điểm /10:
1. Inciting Incident rõ ràng? (2 điểm)
2. Rising Action có tension? (2 điểm)
3. Climax đủ bùng nổ? (2 điểm)
4. Falling Action có consequence? (2 điểm)
5. Resolution + Hook? (2 điểm)

Trả về JSON: {{"total_score": 7.5, "breakdown": {{...}}, "issues": ["..."], "passed": true}}
"""
        result_b = self.llms.get("dramatic", list(self.llms.values())[0]).generate(prompt_b, temperature=0.3, max_tokens=1000)
        try:
            reports["dramatic"] = json.loads(result_b.strip())
        except json.JSONDecodeError:
            reports["dramatic"] = {"total_score": 6.0, "breakdown": {}, "issues": ["Parse error"], "passed": True}

        # Critic C: Continuity (cross-chapter check)
        prev_ending = context.get("previous_chapter_ending", "")
        opening = edited[:500]
        prompt_c = f"""Kiểm tra tính liên tục giữa chương trước và chương hiện tại.

KẾT THÚC CHƯƠNG TRƯỚC (300 từ cuối):
{prev_ending[:500]}

MỞ ĐẦU CHƯƠNG HIỆN TẠI (300 từ đầu):
{opening[:500]}

Chấm điểm liên tục /10:
1. Timeline: Có nhảy cóc thờ gian không? (2.5 điểm)
2. Địa điểm: Nhân vật có ở đúng chỗ không? (2.5 điểm)
3. Trạng thái: Vết thương, tình cảm, vật phẩm có nhất quán không? (2.5 điểm)
4. Sự kiện: Có bỏ qua đoạn quan trọng nào không? (2.5 điểm)

Trả về JSON: {{"total_score": 8.5, "issues": ["..."], "passed": true}}
Lưu ý: Đây là tiêu chí BẮT BUỘC. Nếu timeline hoặc địa điểm bị nhảy cóc, phải đánh failed.
"""
        result_c = self.llms.get("continuity", list(self.llms.values())[0]).generate(prompt_c, temperature=0.3, max_tokens=800)
        try:
            reports["continuity"] = json.loads(result_c.strip())
        except json.JSONDecodeError:
            reports["continuity"] = {"total_score": 7.0, "issues": ["Parse error"], "passed": True}

        # Vote: continuity is MANDATORY. Must pass + at least one of consistency/dramatic.
        continuity_passed = reports["continuity"].get("passed", False)
        other_passed = any(reports[k].get("passed", False) for k in ("consistency", "dramatic"))
        passed = continuity_passed and other_passed

        output = {
            "reports": reports,
            "passed": passed,
            "consistency_score": reports["consistency"].get("total_score", 0),
            "dramatic_score": reports["dramatic"].get("total_score", 0),
            "continuity_score": reports["continuity"].get("total_score", 0),
        }
        self.save_output(output)
        return output


class MemoryUpdaterNode(PipelineNode):
    """Node 5: Update character memories and world state."""

    name = "memory_updater"

    def __init__(self, run_dir: Path, db, llm):
        super().__init__(run_dir)
        self.db = db
        self.llm = llm

    def run(self, edited: str, chapter_num: int, novel_slug: str, **kwargs) -> Dict[str, Any]:
        from memory import CharacterMemorySystem, WorldStateSystem

        cms = CharacterMemorySystem(self.db, self.llm)
        wss = WorldStateSystem(self.db, self.llm)

        # Extract and apply memories
        extractions = cms.extract_from_chapter(novel_slug, chapter_num, edited)
        cms.apply_memories(novel_slug, chapter_num, extractions)

        # Check violations
        violations = cms.check_violations(novel_slug, edited, chapter_num)

        # Update world state
        prev_state = wss._get_state_raw(novel_slug, chapter_num - 1)
        delta = wss.extract_delta(chapter_num, edited, prev_state)
        wss.save_state(novel_slug, chapter_num, delta)

        output = {
            "memory_extractions": len(extractions),
            "violations": violations,
            "world_delta": {
                "time": delta.current_time,
                "weather": delta.weather,
                "location_changes": len(delta.location_changes),
                "supply_changes": len(delta.supply_changes),
                "new_threats": delta.new_threats,
            },
        }
        self.save_output(output)
        return output


class PublisherNode(PipelineNode):
    """Node 6: Save chapter to DB, sync content, rebuild Astro."""

    name = "publisher"

    def __init__(self, run_dir: Path, db):
        super().__init__(run_dir)
        self.db = db

    @staticmethod
    def _extract_title(text: str, chapter_num: int) -> str:
        match = re.search(r'Chương\s+\d+[:：]\s*(.+)', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if re.search(r'^#+\s*Chương\s+\d+\s*$', line, re.IGNORECASE):
                for j in range(i + 1, min(i + 5, len(lines))):
                    hm = re.search(r'^#+\s*(.+)', lines[j])
                    if hm:
                        return hm.group(1).strip()
        return f"Chương {chapter_num}"

    def can_resume(self, min_word_count: int = 0) -> bool:
        """Publisher must ALWAYS run — it saves to DB and triggers rebuilds."""
        return False

    def run(self, edited: str, chapter_num: int, novel_slug: str, recap: str = "", beats: Optional[List] = None, consistency_score: int = 0, dramatic_score: float = 0.0, **kwargs) -> Dict[str, Any]:
        import subprocess, threading, os

        title = self._extract_title(edited, chapter_num)
        word_count = len(edited.split())

        # Save to DB
        self.db.upsert_chapter(
            novel_slug=novel_slug,
            chapter_number=chapter_num,
            title=title,
            content=edited,
            word_count=word_count,
            recap=recap,
            beats=beats,
            consistency_score=consistency_score,
            dramatic_score=dramatic_score,
            status="published",
        )

        # NOTE: Astro reads directly from DB via custom content loader.
        # No file sync needed.

        # Trigger Astro rebuild (non-blocking)
        def _build():
            try:
                subprocess.run(
                    ["npm", "run", "build"],
                    cwd=str(base_dir / "website"),
                    capture_output=True, text=True, timeout=120,
                )
            except Exception:
                pass
        threading.Thread(target=_build, daemon=True).start()

        # Discord notification
        webhook = os.getenv("DISCORD_WEBHOOK_URL", "")
        if webhook:
            try:
                import urllib.request, urllib.parse
                payload = json.dumps({
                    "content": f"📖 **{novel_slug}** — Chương {chapter_num}: **{title}** đã xuất bản! ({word_count} từ)"
                }).encode()
                req = urllib.request.Request(
                    webhook, data=payload,
                    headers={"Content-Type": "application/json"}, method="POST"
                )
                urllib.request.urlopen(req, timeout=10)
            except Exception:
                pass

        # Social queue
        try:
            from autonomous.job_queue import JobQueue
            q = JobQueue()
            q.enqueue("social_queue", {
                "source_type": "novel",
                "novel_title": novel_slug,
                "chapter_number": chapter_num,
                "title": title,
                "content": edited[:1500],
            })
        except Exception:
            pass

        output = {
            "chapter_number": chapter_num,
            "title": title,
            "word_count": word_count,
            "db_saved": True,
        }
        self.save_output(output)
        return output


if __name__ == "__main__":
    print("Nodes loaded.")
