#!/usr/bin/env python3
"""Write and publish Chapter 4 using chunked generation."""
import sys
import json
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from config import CONTENT_DIR
from llm_client import MultiLLMClient
from novel_agents import ChapterWriterAgent, NovelEditorAgent
from novel_publisher import NovelPublisher
from story_bible import StoryBible

NOVEL_DIR = CONTENT_DIR / 'novels' / 'default'
CHAPTERS_DIR = NOVEL_DIR / 'chapters'

# Load bible
bible = StoryBible(NOVEL_DIR)
context = bible.get_context_for_chapter(4)
print(f'[INFO] Context length: {len(context)} chars')

llm = MultiLLMClient()
writer = ChapterWriterAgent(llm)
editor = NovelEditorAgent(llm)

# Step 1: Write draft (chunked)
print('[INFO] Writing Chapter 4 draft (3 chunks)...')
try:
    draft = writer.write(context, 4, 3000)
except Exception as e:
    print(f'[FAILED] {e}')
    sys.exit(1)
print(f'[INFO] Draft: {len(draft)} chars')

# Step 2: Edit
print('[INFO] Editing...')
world_summary = f"Thế giới: {bible.bible['world_setting']['overview']}\nHệ thống: {bible.bible['power_system']['name']}"
edited = editor.edit(draft, world_summary)
print(f'[INFO] Edited: {len(edited)} chars')

# Step 3: Recap
print('[INFO] Generating recap...')
recap = editor.write_recap(edited, 4)

# Step 4: Save
chapter_data = {
    "chapter_number": 4,
    "title": f"Chương 4: Liên Minh Nhỏ Bé",
    "content": edited,
    "word_count": len(edited),
    "recap": recap,
    "published_at": datetime.now().isoformat(),
}
CHAPTERS_DIR.mkdir(parents=True, exist_ok=True)
filepath = CHAPTERS_DIR / 'chapter_004.json'
with open(filepath, 'w', encoding='utf-8') as f:
    json.dump(chapter_data, f, ensure_ascii=False, indent=2)
print(f'[INFO] Saved: {filepath}')

# Step 5: Update bible
bible.bible['meta']['chapters_written'] = 4
bible.bible['meta']['updated_at'] = datetime.now().isoformat()
bible.save()

# Step 6: Publish
print('[INFO] Publishing HTML...')
publisher = NovelPublisher()
publisher.rebuild_all()
print('[SUCCESS] Chapter 4 published!')
print(f'URL: https://tuzy.vn/novel/default/chuong-004.html')
