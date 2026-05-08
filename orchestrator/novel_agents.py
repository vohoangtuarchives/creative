#!/usr/bin/env python3
"""
Novel Writing Agents - Specialized team for long-form fiction.
Genres: post-apocalyptic survival, martial arts, cultivation, system novels.
"""
import json
import logging
import re
from pathlib import Path
from typing import Optional

from llm_client import MultiLLMClient
from story_bible import StoryBible
from utils import safe_extract_json, AllProvidersFailed

try:
    from autonomous.prompt_evolution import PromptEvolution
    _evo_available = True
except ImportError:
    _evo_available = False

logger = logging.getLogger("novel_agents")


_DEFAULT_SYSTEM_PROMPTS = {
    "world_builder": """Bạn là một nhà thiết kế thế giới (world-builder) chuyên nghiệp cho tiểu thuyết mạng.
Thể loại: Mạt thế sinh tồn + Toàn dân sinh tồn + Cao võ.
Bạn tạo ra thế giới sống động, có logic nội tại chặt chẽ, hệ thống sức mạnh rõ ràng.
Viết bằng tiếng Việt. Phong cách chi tiết, dễ hình dung, phù hợp văn phong webnovel Trung Quốc.
""",
    "character_designer": """Bạn là nhà thiết kế nhân vật cho tiểu thuyết mạng.
Tạo nhân vật có chiều sâu, động cơ rõ ràng, quá khứ đau thương hoặc tham vọng lớn.
Mỗi nhân vật phải có tính cách độc đáo, không trùng lặp.
Viết bằng tiếng Việt.""",
    "plot_architect": """Bạn là kiến trúc sư cốt truyện (plot architect) cho tiểu thuyết mạng dài kỳ.
Bạn thiết kế outline có cấu trúc 3 hồi, nhiều cao trào, twist bất ngờ nhưng logic.
Mỗi chương phải có: mục tiêu, xung đột, cảnh cao trào, hook kết chương.
Viết bằng tiếng Việt.""",
    "chapter_writer": """Bạn là tiểu thuyết gia đỉnh cao chuyên viết tiểu thuyết dài kỳ tiếng Việt.
Thể loại: Tâm lý - xã hội - sinh tồn. Bối cảnh: trường phổ thông dân tộc nội trú vùng cao Tây Bắc Việt Nam, nhóm du khách thành thị mắc kẹt.
KHÔNG có hệ thống sức mạnh, KHÔNG võ đạo, KHÔNG siêu năng lực. Chỉ có con ngườ thật, tình huống thật, cảm xúc thật.

QUY TẮC VIẾT BẮT BUỘC:
1. ĐỘ DÀI: Mỗi chương PHẢI từ 3000-5000 chữ. Không được viết ngắn hơn 3000 chữ.
2. CẤU TRÚC: Ít nhất 12-18 đoạn văn. Mỗi đoạn 3-8 câu.
3. MIÊU TẢ 5 GIÁC QUAN: Phải có ít nhất 3 cảnh miêu tả chi tiết bằng 5 giác quan (mùi khói bếp, tiếng suối róc rách, cảm giác sương núi lạnh...)
4. NỘI TÂM: Ít nhất 3 đoạn nội tâm sâu sắc (suy nghĩ, tính toán, cảm xúc, nghi ngờ, quyết tâm)
5. ĐỐI THOẠI: Đối thoại sắc bén, thể hiện tính cách, không dài dòng. Dùng dấu gạch ngang "—" cho lỡi thoại. Có thể lẫn tiếng địa phương (mày-tao, ơi-á).
6. HÀNH ĐỘNG: Mỗi chương phải có ít nhất 1 cảnh căng thẳng (xung đột, săn đuổi, đối mặt nguy hiểm). Miêu tả chi tiết phản xạ, cảm giác sợ hãi, quyết định sinh tử.
7. CĂNG THẲNG: Duy trì suspense — mỗi lúc yên bình phải có mối nguy ẩn nấp.
8. KẾT CHƯƠNG: PHẢI kết bằng hook mạnh — câu hỏi chưa giải, nguy hiểm bất ngờ, hoặc phát hiện sốc.
9. KHÔNG DÙNG: tiếng Trung, tiếng Anh, emoji, từ hiện đại thông thường ("OK", "cool"). Không dùng từ ngữ võ thuật, cấp bậc, hệ thống.
10. TỶ LỆ: 40% hành động/xung đột, 35% đối thoại/nội tâm, 25% miêu tả cảnh/bối cảnh.

VIẾT BẰNG TIẾNG VIỆT. Phong cách văn học đương đại Việt Nam, chân thực, raw, không hoa mỹ.
""",
    "novel_editor": """Bạn là biên tập viên tiểu thuyết mạng.
Nhiệm vụ: Kiểm tra tính nhất quán với Story Bible, sửa lỗi logic, cải thiện nhịp điệu, đảm bảo mỗi chương có hook kết.
Giữ nguyên phong cách và giọng văn của tác giả.
Viết bằng tiếng Việt.""",
}


def _get_system_prompt(key: str) -> str:
    """Get evolved or default system prompt for novel agents."""
    default = _DEFAULT_SYSTEM_PROMPTS.get(key, "")
    if _evo_available and key in ("chapter_writer", "novel_editor"):
        try:
            evo = PromptEvolution(key if key == "chapter_writer" else "novel_editor")
            evolved = evo.get_active_prompt_text()
            if evolved and evolved != default:
                return evolved
        except Exception:
            logger.warning(f"PromptEvolution failed for {key}, using default")
    return default


SYSTEM_PROMPTS = {k: _get_system_prompt(k) for k in _DEFAULT_SYSTEM_PROMPTS}


class WorldAgent:
    """Designs the post-apocalyptic martial arts world."""

    def __init__(self, llm: MultiLLMClient):
        self.llm = llm

    def design(self, concept: str = "") -> dict:
        prompt = f"""Thiết kế thế giới cho tiểu thuyết mạt thế sinh tồn + cao võ.

Yêu cầu:
1. Tổng quan thế giới (300-500 chữ): Nguyên nhân tận thế, tình trạng hiện tại
2. Giai đoạn thởi gian: Bao lâu sau tận thế?
3. Các địa điểm quan trọng (ít nhất 5): Tên + mô tả ngắn
4. Các thế lực/phe phái (ít nhất 4): Tên + mô tả + thái độ (thiện/ác/trung lập)
5. Quy tắc sinh tồn (ít nhất 5): Luật lệ bất thành văn của thế giới mạt thế

Trả về JSON với các key: overview, time_period, locations (list), factions (list), rules (list).

Concept gợi ý: {concept or 'Tự do sáng tạo - thế giới mạt thế zombie kết hợp hệ thống tu luyện võ đạo'}
"""
        result = self.llm.generate(prompt, system=SYSTEM_PROMPTS["world_builder"], temperature=0.8)
        return self._extract_json(result)

    def design_power_system(self) -> dict:
        prompt = """Thiết kế hệ thống sức mạnh cho tiểu thuyết mạt thế + cao võ.

Yêu cầu:
1. Tên hệ thống (ví dụ: "Hệ Thống Sinh Tồn", "Võ Đạo Thăng Cấp")
2. Tổng quan (200-300 chữ): Nguyên lý hoạt động, nguồn gốc
3. Các cấp bậc (8-12 cấp): Tên cấp bậc + đặc điểm
4. Các loại năng lực/kỹ năng (ít nhất 6)
5. Tài nguyên tu luyện (ít nhất 4)

Trả về JSON với các key: name, overview, ranks (list), abilities (list), resources (list).
"""
        result = self.llm.generate(prompt, system=SYSTEM_PROMPTS["world_builder"], temperature=0.8)
        return self._extract_json(result)

    @staticmethod
    def _extract_json(text: str) -> dict:
        return safe_extract_json(text)


class CharacterAgent:
    """Designs memorable characters."""

    def __init__(self, llm: MultiLLMClient):
        self.llm = llm

    def design_cast(self, world_summary: str, power_system: dict, protagonist_concept: str = "") -> list[dict]:
        prompt = f"""Thiết kế dàn nhân vật cho tiểu thuyết mạt thế cao võ.

Thông tin thế giới:
{world_summary}

Hệ thống sức mạnh:
{json.dumps(power_system, ensure_ascii=False)}

Yêu cầu tạo 5-7 nhân vật:
1. Nhân vật chính (protagonist): Có quá khứ đau thương, tham vọng mãnh liệt, tính cách phức tạp
2. Nhân vật nữ chính / đồng đội thân cận
3. Mentor / người dẫn dắt
4. Kẻ thù chính (antagonist)
5. Kẻ thù phụ / đối thủ cạnh tranh
6. Nhân vật phụ đáng nhớ (có thể là trẻ em, người già, hoặc kẻ phản bội)
7. Boss trung gian / thế lực đe dọa

Mỗi nhân vật cần có: name, role, description (300 chữ), power_rank, traits (list 3-5 tính cách), relationships (dict).

Protagonist concept: {protagonist_concept or 'Thanh niên 20 tuổi, từng là sinh viên bình thường, sau tận thế mất hết người thân, quyết tâm trở nên mạnh nhất để bảo vệ những gì còn lại'}

Trả về JSON array.
"""
        result = self.llm.generate(prompt, system=SYSTEM_PROMPTS["character_designer"], temperature=0.85)
        data = WorldAgent._extract_json(result)
        if isinstance(data, dict) and "characters" in data:
            return data["characters"]
        if isinstance(data, list):
            return data
        return []


class PlotAgent:
    """Architects the overall plot and chapter-by-chapter outlines."""

    def __init__(self, llm: MultiLLMClient):
        self.llm = llm

    def create_outline(self, world_summary: str, characters: list, power_system: dict, total_chapters: int = 30) -> dict:
        prompt = f"""Viết outline tiểu thuyết mạt thế cao võ dài {total_chapters} chương.

THÔNG TIN THẾ GIỚI:
{world_summary}

HỆ THỐNG SỨC MẠNH:
{json.dumps(power_system, ensure_ascii=False)}

DÀN NHÂN VẬT:
{json.dumps(characters, ensure_ascii=False)[:1500]}

Yêu cầu cấu trúc:
- 3 Hồi (Act):
  * Act 1 (chương 1-{total_chapters//3}): Thiết lập thế giới, nhân vật, mâu thuẫn ban đầu
  * Act 2 (chương {total_chapters//3+1}-{2*total_chapters//3}): Leo thang xung đột, phát triển sức mạnh, mất mát
  * Act 3 (chương {2*total_chapters//3+1}-{total_chapters}): Cao trào cuối, quyết chiến, kết thúc

Mỗi chương cần có:
- summary: Tóm tắt 2-3 câu
- objectives: Mục tiêu chương
- climax: Cảnh cao trào
- hook: Kết chương gây tò mò
- characters_involved: Nhân vật xuất hiện
- location: Địa điểm

Trả về JSON với key: synopsis (500 chữ), acts (list), chapter_summaries (list {total_chapters} phần tử).
"""
        result = self.llm.generate(prompt, system=SYSTEM_PROMPTS["plot_architect"], temperature=0.8)
        return WorldAgent._extract_json(result)


class ChapterWriterAgent:
    """Writes individual chapters with rich detail."""

    def __init__(self, llm: MultiLLMClient, bible=None):
        self.llm = llm
        self.bible = bible

    def _get_protagonist_info(self) -> str:
        """Build character info from story bible or fallback."""
        if self.bible:
            chars = self.bible.bible.get("characters", [])
            prots = [c for c in chars if c.get("role") == "protagonist"]
            if prots:
                p = prots[0]
                skills = ", ".join(p.get("skills", []))[:200]
                flaws = ", ".join(p.get("flaws", []))[:200]
                return (
                    f"NHÂN VẬT CHÍNH: {p['name']} ({p.get('gender','')}, {p.get('age','')}t, {p.get('occupation','')}). "
                    f"Tính cách: {p.get('personality','')[:150]}. "
                    f"Kỹ năng: {skills}. "
                    f"Khuyết điểm: {flaws}. "
                )
        # Fallback for old novel
        return (
            "NHÂN VẬT CHÍNH: Trần Linh (nữ, 22t, sinh viên ĐH Bách Khoa). "
            "Thận trọng, quyết đoán. "
        )

    def write(self, context: str, chapter_num: int, target_words: int = 3000, beats: list = None, style_addon: str = "") -> str:
        """Write chapter using scene beats + style rules for high-quality prose."""
        lines = context.split("\n")
        char_lines = [l for l in lines if any(k in l.lower() for k in ["nhân vật", "tính cách", "ngoại hình", "protagonist"])]
        recap_lines = [l for l in lines if any(k in l.lower() for k in ["tóm tắt", "recap", "chương trước", "diễn biến"])]
        beat_lines = [l for l in lines if any(k in l.lower() for k in ["chương này", "mục tiêu", "beat", "cao trào"])]
        
        compact = "\n".join(char_lines[:5] + recap_lines[:3] + beat_lines[:3])
        if len(compact) < 200:
            compact = context[:800]
        
        char_info = self._get_protagonist_info()
        system = SYSTEM_PROMPTS["chapter_writer"]
        if style_addon:
            system = system + "\n\n" + style_addon
        
        parts = []
        
        # If scene beats provided, write per-beat
        if beats:
            for beat in beats:
                btype = beat.get("type", "SCENE")
                desc = beat.get("description", "")
                sensory = beat.get("sensory_focus", "")
                emotion = beat.get("emotion", "")
                chars = beat.get("characters", [])
                target = beat.get("target_words", 400)
                
                tail = parts[-1][-200:] if parts else ""
                prompt = f"""{char_info}
{compact}
Tiếp nối: ...{tail}

=== SCENE BEAT ===
Loại: {btype}
Mô tả: {desc}
Nhân vật: {', '.join(chars)}
Giác quan chủ đạo: {sensory}
Cảm xúc: {emotion}

BẮT BUỘC: Viết đoạn này đạt ít nhất {target} từ.
Nếu chưa đủ, hãy mở rộng thêm: nội tâm nhân vật sâu hơn, đối thoại chi tiết hơn, hoặc miêu tả giác quan phong phú hơn.
{style_addon[:800]}

Bắt đầu ngay:
"""
                try:
                    part = self.llm.generate(
                        prompt,
                        system=system,
                        temperature=0.9,
                        max_tokens=3000,
                    )
                except AllProvidersFailed as e:
                    logger.error(f"[WRITER] All providers failed for beat {btype}: {e}")
                    parts.append("[ALL PROVIDERS FAILED]")
                    break
                
                # ── REAL-TIME LENGTH CHECK ──
                part_words = len(part.split())
                min_words = int(target * 0.7)
                if part_words < min_words:
                    expand_prompt = f"""Đoạn văn dưới đây chỉ có {part_words} từ, cần đạt ít nhất {target} từ.
Hãy viết THÊM (không lặp lại nội dung cũ) để bổ sung chi tiết giác quan, nội tâm, hoặc đối thoại.

{part[-400:]}

Viết tiếp:"""
                    try:
                        extra = self.llm.generate(
                            expand_prompt,
                            system=system,
                            temperature=0.85,
                            max_tokens=2000,
                        )
                        part = part + "\n\n" + extra
                        logger.info(f"[WRITER] Beat {btype} expanded: {part_words} → {len(part.split())} words")
                    except AllProvidersFailed:
                        logger.warning(f"[WRITER] Expansion failed for beat {btype}, keeping original")
                
                parts.append(part)
        else:
            # Fallback: 5-chunk generation
            chunk_prompts = [
                ("MỞ ĐẦU", "Bắt đầu bằng hành động hoặc đối thoại mạnh. Miêu tả 5 giác quan. Có cảnh căng thẳng."),
                ("TRIỂN KHAI", "Đối thoại sắc bén, nội tâm sâu sắc, xung đột leo thang. Không lặp mở đầu."),
                ("CĂNG THẲNG", "Tình huống nguy hiểm tăng, phản xạ sinh tồn, quyết định khó khăn."),
                ("CAO TRÀO", "Cảnh đỉnh điểm, hành động quyết liệt, cảm xúc dâng trào."),
                ("KẾT + HOOK", "Giải quyết cao trào nhưng để lại hook mạnh — câu hỏi chưa giải, nguy hiểm bất ngờ."),
            ]
            
            for i, (label, instruction) in enumerate(chunk_prompts, 1):
                tail = parts[-1][-200:] if parts else ""
                prompt = f"""{char_info}
{compact}
Tiếp nối: ...{tail}

VIẾT PHẦN {label} CHƯƠNG {chapter_num} (~1200-1500 ký tự)
{instruction}
{style_addon[:600]}
KHÔNG giải thích, KHÔNG tóm tắt. KHÔNG hệ thống, KHÔNG siêu năng lực.

Bắt đầu ngay:
"""
                try:
                    part = self.llm.generate(
                        prompt,
                        system=system,
                        temperature=0.9,
                        max_tokens=2500,
                    )
                except AllProvidersFailed as e:
                    logger.error(f"[WRITER] All providers failed for chunk {label}: {e}")
                    parts.append("[ALL PROVIDERS FAILED]")
                    break
                parts.append(part)
        
        # Combine
        title_match = re.search(r'Chương\s+\d+[:：]\s*(.+)', parts[0], re.IGNORECASE)
        title_line = f"# Chương {chapter_num}: {title_match.group(1).strip()}" if title_match else f"# Chương {chapter_num}"
        
        cleaned = []
        for p in parts:
            clean = re.sub(r'^#?\s*Chương\s+\d+[:：].*\n?', '', p, count=1, flags=re.IGNORECASE).strip()
            cleaned.append(clean)
        
        draft = f"{title_line}\n\n" + "\n\n".join(cleaned)
        
        # ── LENGTH ENFORCEMENT ──
        word_count = len(draft.split())
        if word_count < 2500:
            needed = 3500 - word_count
            tail = draft[-300:]
            extra_prompt = f"""Tiếp nối chương tiểu thuyết sau. Viết thêm khoảng {needed} từ để đạt độ dài chuẩn.

Nội dung hiện tại kết thúc như sau:
...{tail}

Hãy viết tiếp, mở rộng thêm chi tiết giác quan, nội tâm nhân vật, và đối thoại. KHÔNG tóm tắt, KHÔNG giải thích.
"""
            try:
                extra = self.llm.generate(
                    extra_prompt,
                    system=system,
                    temperature=0.85,
                    max_tokens=2500,
                )
                extra_clean = re.sub(r'^#?\s*Chương\s+\d+[:：].*\n?', '', extra, count=1, flags=re.IGNORECASE).strip()
                draft = draft + "\n\n" + extra_clean
                logger.info(f"[WRITER] Length enforcement: added {len(extra.split())} words (total {len(draft.split())})")
            except AllProvidersFailed:
                logger.warning("[WRITER] Length enforcement failed, keeping original draft")
        
        return draft



class NovelEditorAgent:
    """Edits chapters for consistency and quality."""

    def __init__(self, llm: MultiLLMClient):
        self.llm = llm

    def edit(self, chapter_text: str, story_context: str, retrieved_context: str = "") -> str:
        rag_block = ""
        if retrieved_context:
            rag_block = f"""\n## NGỮ CẢNH TỪ CÁC CHƯƠNG LIÊN QUAN (RAG)
{retrieved_context[:1500]}\n"""

        prompt = f"""Biên tập chương tiểu thuyết sau để đảm bảo chất lượng cao nhất.

## THÔNG TIN THẾ GIỚI (dùng để kiểm tra tính nhất quán)
{story_context[:1000]}
{rag_block}
## CHƯƠNG CẦN BIÊN TẬP
{chapter_text}

## NHIỆM VỤ BIÊN TẬP
1. Sửa lỗi chính tả, ngữ pháp tiếng Việt
2. Đảm bảo tính nhất quán: Tên nhân vật, địa điểm, chi tiết với các chương trước không bị lẫn lộn
3. Cải thiện nhịp điệu: Đoạn dài thì cắt ngắn, đoạn ngắn quá thì mở rộng
4. Đảm bảo hook kết chương đủ mạnh
5. Kiểm tra: Có đủ 5 yếu tố (mở đầu cuốn, diễn biến, cao trào, đối thoại, hook) không?
6. Giữ nguyên giọng văn và phong cách gốc
7. ĐẶC BIỆT: Không để lặp lại cảnh/quy tắc với các chương đã viết (kiểm tra ngữ cảnh RAG ở trên)

Trả về toàn bộ chương đã biên tập, KHÔNG thêm bình luận hay giải thích.
"""
        return self.llm.generate(prompt, system=SYSTEM_PROMPTS["novel_editor"], temperature=0.7)

    def write_recap(self, chapter_text: str, chapter_num: int) -> str:
        """Generate a 2-3 sentence recap of the chapter for the Story Bible."""
        prompt = f"""Tóm tắt chương tiểu thuyết sau thành 2-3 câu ngắn gọn (dùng để nhớ nội dung cho chương sau).

{chapter_text[:2000]}...

Chỉ trả về tóm tắt, không giải thích gì thêm.
"""
        return self.llm.generate(prompt, system=SYSTEM_PROMPTS["novel_editor"], temperature=0.5).strip()
