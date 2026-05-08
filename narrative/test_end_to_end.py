#!/usr/bin/env python3
"""Test end-to-end: write 1 chapter with Narrative pipeline."""
import os
import sys
from pathlib import Path
_BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BASE / "orchestrator"))
sys.path.insert(0, str(_BASE / "narrative"))

from db import NarrativeDB
from pipeline import NarrativePipeline, MultiNovelOrchestrator
from llm_client import MultiLLMClient, LLMWrapper, ProviderConfig
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

# Load .env manually since python-dotenv is not installed
_ENV_PATH = BASE_DIR / ".env"
if _ENV_PATH.exists():
    with open(_ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, val = line.split("=", 1)
                os.environ.setdefault(key, val)
    print("[0] Loaded .env")
else:
    print("[0] .env not found")

# Override primary to use chat completions (faster than responses API)
os.environ["LLM_PRIMARY_TYPE"] = "chat"
os.environ["LLM_PRIMARY_BASE_URL"] = "https://api.trannhatcse.tokyo/v1"

NOVEL_SLUG = "test-narrative"
NOVEL_TITLE = "Tiếng Vọng Thung Lũng"

print("=== NARRATIVE END-TO-END TEST ===\n")

# 1. Setup DB
db = NarrativeDB()
print("[1] DB connected.")

# Cleanup if exists
try:
    db.client.query('DELETE Chapter FILTER .novel.slug = "test-narrative"')
    db.client.query('DELETE CharacterMemory FILTER .character.novel.slug = "test-narrative"')
    db.client.query('DELETE Character FILTER .novel.slug = "test-narrative"')
    db.client.query('DELETE WorldState FILTER .novel.slug = "test-narrative"')
    db.client.query('DELETE Novel FILTER .slug = "test-narrative"')
    print("[1] Cleaned old test data.")
except Exception:
    pass

# 2. Create novel
novel = db.create_novel(NOVEL_SLUG, NOVEL_TITLE, ["tâm lý", "xã hội", "sinh tồn"], 30)
print(f"[2] Novel created: {novel.title}")

# 3. Create characters with initial memories
c1 = db.create_character(NOVEL_SLUG, "Mùa Văn Sơn", "protagonist",
    "Thầy giáo dân tộc vùng cao, 28 tuổi. Tính thận trọng, hay lo, nhưng quyết đoán trong nguy hiểm.",
    ["thận trọng", "bảo vệ ngưới yếu", "tự trách", "kiên cường"])
db.add_memory(NOVEL_SLUG, "Mùa Văn Sơn", 0, "private", "trauma",
    "Em gái 15 tuổi mất tích ở thung lũng cách đây 3 năm, chưa tìm thấy thi thể.", -0.9, "tiếng suối róc rách lúc nửa đêm")
db.add_memory(NOVEL_SLUG, "Mùa Văn Sơn", 0, "hidden", "secret",
    "Sơn từng bị trầm cảm nặng trước khi dịch bùng phát, đã tự tử hụt một lần.", -0.95, "mùi thuốc trừ sâu")

c2 = db.create_character(NOVEL_SLUG, "Hà My", "protagonist",
    "Cô giáo trẻ từ thành phố tình nguyện về. Thông minh, lạc quan nhưng đang dần vỡ vụn.",
    ["lạc quan", "máu liều", "giấu cảm xúc", "quyết tâm"])
db.add_memory(NOVEL_SLUG, "Hà My", 0, "private", "secret",
    "Cô đang mang thai 2 tháng, không ai biết. Cha của đứa trẻ đã chết trong đợt dịch đầu tiên.", -0.7, "mùi chanh tươi")

c3 = db.create_character(NOVEL_SLUG, "Đức Anh", "supporting",
    "Học sinh lớp 11, mồ côi cha mẹ. Im lặng, trung thành, giỏi sửa chữa đồ điện.",
    ["trung thành", "im lặng", "khéo tay", "sợ bị bỏ rơi"])
db.add_memory(NOVEL_SLUG, "Đức Anh", 0, "public", "loss",
    "Bố mẹ chết trong đợt dịch đầu, cậu tự đi bộ 20km đến trường.", -0.8, "tiếng xe cứu thương rúc cả đêm")

print(f"[3] Characters created: {c1.name}, {c2.name}, {c3.name}")
print(f"[3] Memories injected: 5")

# 4. Setup LLMs
llm = MultiLLMClient()
llms = {
    "primary": LLMWrapper(llm, "primary"),
    "kimi": LLMWrapper(llm, "fallback"),
    "deepseek": LLMWrapper(llm, "deepseek"),
    "minimax": LLMWrapper(llm, "minimax"),
}
print("[4] LLMs initialized.")

# 5. Create pipeline
run_root = BASE_DIR / 'narrative' / 'runs'
pipeline = NarrativePipeline(
    novel_slug=NOVEL_SLUG,
    run_root=run_root,
    db=db,
    llms=llms,
    rag_client=None,  # Skip RAG for test
)
print("[5] Pipeline ready.")

# 6. Write chapter 1
print("\n[6] WRITING CHAPTER 1...\n")
result = pipeline.write_chapter(chapter_num=1, target_words=2500)

print(f"\n=== RESULT ===")
print(f"Status: {result['status']}")
print(f"Words: {result.get('word_count', 0)}")
print(f"Consistency: {result.get('consistency_score')}")
print(f"Dramatic: {result.get('dramatic_score')}")

# Show first 500 chars
if result.get('edited'):
    print(f"\nPreview:\n{result['edited'][:500]}...")

db.close()
print("\n=== TEST COMPLETE ===")