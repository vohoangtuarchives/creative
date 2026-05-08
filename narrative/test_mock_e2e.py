#!/usr/bin/env python3
"""End-to-end test with MOCK LLM to validate DAG pipeline logic."""
import sys
import json
from pathlib import Path
_BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BASE / "orchestrator"))
sys.path.insert(0, str(_BASE / "narrative"))

from db import NarrativeDB
from pipeline import NarrativePipeline
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR


class MockLLM:
    """Mock LLM that returns deterministic, valid responses for each node."""

    def __init__(self):
        self.call_log = []

    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 1000, **kwargs) -> str:
        self.call_log.append(("generate", prompt[:60], max_tokens))
        prompt_lower = prompt.lower()

        # Beat planner
        if "beat" in prompt_lower or "scene beats" in prompt_lower:
            return json.dumps([
                {
                    "type": "HOOK",
                    "description": "Mùa Văn Sơn đứng trên đèo, nhìn xuống thung lũng sương giăng. Tiếng suối róc rách như tiếng em gái.",
                    "characters": ["Mùa Văn Sơn"],
                    "sensory_focus": "sương giăng, tiếng suối",
                    "emotion": "lo âu",
                    "target_words": 600,
                },
                {
                    "type": "DEVELOPMENT",
                    "description": "Hà My phát hiện vết máu trên bậc thang đá. Cô giấu đi, không muốn Sơn lo lắng thêm.",
                    "characters": ["Hà My", "Mùa Văn Sơn"],
                    "sensory_focus": "vết máu khô, gió rét",
                    "emotion": "giấu giếm, lo sợ",
                    "target_words": 800,
                },
                {
                    "type": "CONFRONTATION",
                    "description": "Đức Anh nghe thấy tiếng động trong bếp. Cậu cầm dao đi vào, run rẩy.",
                    "characters": ["Đức Anh"],
                    "sensory_focus": "tiếng kim loại rơi, bóng tối",
                    "emotion": "sợ hãi",
                    "target_words": 700,
                },
                {
                    "type": "CLIMAX",
                    "description": "Sơn đối mặt với ngườì lạ trong sương. Hà My đứng sau lưng anh, tay đặt lên bụng.",
                    "characters": ["Mùa Văn Sơn", "Hà My"],
                    "sensory_focus": "mùi máu tanh, tiếng thở gấp",
                    "emotion": "căng thẳng tột độ",
                    "target_words": 800,
                },
                {
                    "type": "RESOLUTION",
                    "description": "Ngườì lạ biến mất. Sơn quay lại, thấy My khóc thầm. Đêm xuống, tiếng suối lại vang.",
                    "characters": ["Mùa Văn Sơn", "Hà My", "Đức Anh"],
                    "sensory_focus": "nước mắt mặn, tiếng suối vô tình",
                    "emotion": "buồn bã, không chắc chắn",
                    "target_words": 600,
                },
            ], ensure_ascii=False)

        # Critic consistency
        if "consistency" in prompt_lower and "chấm điểm" in prompt_lower:
            return json.dumps({
                "total_score": 36,
                "breakdown": {
                    "character": 9,
                    "plot": 9,
                    "world": 9,
                    "style": 9,
                },
                "issues": [],
                "passed": True,
            }, ensure_ascii=False)

        # Critic dramatic
        if "dramatic" in prompt_lower or "cấu trúc dramatic" in prompt_lower:
            return json.dumps({
                "total_score": 8.0,
                "breakdown": {
                    "inciting": 2,
                    "rising": 1.5,
                    "climax": 2,
                    "falling": 1.5,
                    "resolution": 1.0,
                },
                "issues": ["Falling action hơi vội"],
                "passed": True,
            }, ensure_ascii=False)

        # Memory extraction
        if "extract" in prompt_lower and "memory" in prompt_lower:
            return json.dumps([
                {
                    "character_name": "Mùa Văn Sơn",
                    "event_type": "discovery",
                    "description": "Thấy ngườì lạ trong sương, không rõ là bạn hay thù.",
                    "emotional_weight": -0.6,
                    "sensory_anchor": "mùi máu tanh trong sương",
                    "memory_type": "private",
                },
                {
                    "character_name": "Hà My",
                    "event_type": "decision",
                    "description": "Quyết định không nói về vết máu và mang thai.",
                    "emotional_weight": -0.5,
                    "sensory_anchor": "vết máu khô trên đá",
                    "memory_type": "hidden",
                },
            ], ensure_ascii=False)

        # World state delta
        if "world" in prompt_lower and "thay đổi" in prompt_lower:
            return json.dumps({
                "current_time": "Đêm thứ 12, rạng sáng",
                "weather": "Sương mù dày đặc, 8°C",
                "location_changes": {"bếp trường": "có dấu hiệu xâm nhập"},
                "supply_changes": {"gạo": -2},
                "new_threats": ["ngườì lạ trong sương"],
                "new_casualties": [],
            }, ensure_ascii=False)

        # Recap
        if "tóm tắt" in prompt_lower:
            return "Sơn đối mặt ngườì lạ trong sương. My giấu vết máu. Đức Anh nghe tiếng động bếp. Đêm xuống, bí ẩn chưa lờì giải."

        # Editor or writer fallback
        # Return a reasonably long Vietnamese text so word_count > 2500
        return self._fake_chapter_text()

    def _fake_chapter_text(self) -> str:
        paragraphs = []
        for i in range(30):
            paragraphs.append(
                f"Đoạn {i+1}. Mùa Văn Sơn đứng trên đèo cao, gió Tây Bắc rít qua khe đá. "
                "Anh nhìn xuống thung lũng, sương giăng như một tấm vải liệm trắng bao phủ cả làng. "
                "Tiếng suối róc rách vọng lên từ phía dưới, nghe như tiếng em gái anh đang gọi. "
                "Ba năm rồi, từ ngày em mất tích ở con suối ấy, Sơn chưa một đêm nào ngủ yên. "
                "Hà My bước ra sau lưng anh, tay vịn vào thành đá lạnh buốt. "
                "Cô không nói gì, chỉ đứng đó, nhịp thở hòa vào gió. "
                "Trong bụng cô, đứa trẻ hai tháng tuổi đang lớn dần, một bí mật chưa ai hay biết. "
                "Đức Anh ngồi co ro trong bếp, tai dán vào cánh cửa gỗ mục, lắng nghe từng tiếng động lạ. "
                "Cậu cầm con dao găm cha để lại, lòng căng như dây đàn. "
                "Bóng tối ngoài kia dày đặc, và có thứ gì đó đang di chuyển trong sương."
            )
        return "\n\n".join(paragraphs)


# ── Test ──
NOVEL_SLUG = "test-mock-narrative"
NOVEL_TITLE = "Tiếng Vọng Thung Lũng"

print("=== MOCK E2E TEST ===\n")

db = NarrativeDB()
print("[1] DB connected.")

# Cleanup
try:
    db.client.query(f'DELETE Chapter FILTER .novel.slug = "{NOVEL_SLUG}"')
    db.client.query(f'DELETE CharacterMemory FILTER .character.novel.slug = "{NOVEL_SLUG}"')
    db.client.query(f'DELETE Character FILTER .novel.slug = "{NOVEL_SLUG}"')
    db.client.query(f'DELETE WorldState FILTER .novel.slug = "{NOVEL_SLUG}"')
    db.client.query(f'DELETE Novel FILTER .slug = "{NOVEL_SLUG}"')
    print("[1] Cleaned old test data.")
except Exception:
    pass

novel = db.create_novel(NOVEL_SLUG, NOVEL_TITLE, ["tâm lý", "xã hội", "sinh tồn"], 30)
print(f"[2] Novel created: {novel.title}")

c1 = db.create_character(NOVEL_SLUG, "Mùa Văn Sơn", "protagonist",
    "Thầy giáo dân tộc vùng cao, 28 tuổi. Tính thận trọng, hay lo, nhưng quyết đoán trong nguy hiểm.",
    ["thận trọng", "bảo vệ ngườì yếu", "tự trách", "kiên cường"])
c2 = db.create_character(NOVEL_SLUG, "Hà My", "protagonist",
    "Cô giáo trẻ từ thành phố tình nguyện về. Thông minh, lạc quan nhưng đang dần vỡ vụn.",
    ["lạc quan", "máu liều", "giấu cảm xúc", "quyết tâm"])
c3 = db.create_character(NOVEL_SLUG, "Đức Anh", "supporting",
    "Học sinh lớp 11, mồ côi cha mẹ. Im lặng, trung thành, giỏi sửa chữa đồ điện.",
    ["trung thành", "im lặng", "khéo tay", "sợ bị bỏ rơi"])

db.add_memory(NOVEL_SLUG, "Mùa Văn Sơn", 0, "private", "trauma",
    "Em gái 15 tuổi mất tích ở thung lũng cách đây 3 năm, chưa tìm thấy thi thể.", -0.9, "tiếng suối róc rách lúc nửa đêm")
db.add_memory(NOVEL_SLUG, "Mùa Văn Sơn", 0, "hidden", "secret",
    "Sơn từng bị trầm cảm nặng trước khi dịch bùng phát, đã tự tử hụt một lần.", -0.95, "mùi thuốc trừ sâu")
db.add_memory(NOVEL_SLUG, "Hà My", 0, "private", "secret",
    "Cô đang mang thai 2 tháng, không ai biết. Cha của đứa trẻ đã chết trong đợt dịch đầu tiên.", -0.7, "mùi chanh tươi")
db.add_memory(NOVEL_SLUG, "Đức Anh", 0, "public", "loss",
    "Bố mẹ chết trong đợt dịch đầu, cậu tự đi bộ 20km đến trường.", -0.8, "tiếng xe cứu thương rúc cả đêm")

print(f"[3] Characters created: {c1.name}, {c2.name}, {c3.name}")
print(f"[3] Memories injected: 4")

mock = MockLLM()
llms = {
    "primary": mock,
    "kimi": mock,
    "deepseek": mock,
    "minimax": mock,
}
print("[4] Mock LLMs initialized.")

run_root = BASE_DIR / 'narrative' / 'runs'
pipeline = NarrativePipeline(
    novel_slug=NOVEL_SLUG,
    run_root=run_root,
    db=db,
    llms=llms,
    rag_client=None,
)
print("[5] Pipeline ready.")

print("\n[6] WRITING CHAPTER 1 (MOCK)...\n")
result = pipeline.write_chapter(chapter_num=1, target_words=2500)

print(f"\n=== RESULT ===")
print(f"Status: {result['status']}")
print(f"Words: {result.get('word_count', 0)}")
print(f"Consistency: {result.get('consistency_score')}")
print(f"Dramatic: {result.get('dramatic_score')}")
print(f"LLM calls: {len(mock.call_log)}")

# Verify DB state
ch = db.get_chapter(NOVEL_SLUG, 1)
if ch:
    print(f"\n[DB] Chapter saved: #{ch.chapter_number} — {ch.title} ({ch.word_count} từ)")
else:
    print("\n[DB] Chapter NOT saved!")

mems = db.get_memories(NOVEL_SLUG, "Mùa Văn Sơn")
print(f"[DB] Memories for Sơn after chapter: {len(mems)}")

db.close()
print("\n=== MOCK TEST COMPLETE ===")