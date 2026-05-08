#!/usr/bin/env python3
"""Index all existing chapters + bible into Qdrant."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "orchestrator"))

import json
from vector_store import NovelVectorStore
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

NOVEL_DIR = CONTENT_DIR / 'novels' / 'ban-truong'

def main():
    vs = NovelVectorStore()
    novel_slug = "ban-truong"

    # 1. Index story bible entries
    print("Indexing story bible...")
    bible = json.load(open(NOVEL_DIR / "story_bible.json", "r", encoding="utf-8"))

    # Characters
    for char in bible.get("characters", []):
        name = char.get("name", "")
        desc = char.get("description", "") + " " + str(char.get("traits", ""))
        if name and desc.strip():
            vs.index_bible_entry(novel_slug, "character", name, desc)
            print(f"  Character: {name}")

    # World setting
    world = bible.get("world_setting", {})
    if world.get("overview"):
        vs.index_bible_entry(novel_slug, "world", "overview", world["overview"])
        print("  World: overview")

    # Plot outline - chapter summaries
    plot = bible.get("plot_outline", {})
    for i, summary in enumerate(plot.get("chapter_summaries", [])):
        vs.index_bible_entry(novel_slug, "plot", f"chapter_summary_{i+1}", summary)
    print(f"  Plot: {len(plot.get('chapter_summaries', []))} chapter summaries")

    # 2. Index chapters
    print("\nIndexing chapters...")
    chapters = sorted(NOVEL_DIR.glob("chapter_*.json"))
    for ch_file in chapters:
        ch = json.load(open(ch_file, "r", encoding="utf-8"))
        ch_num = ch["chapter_number"]
        title = ch.get("title", f"Chương {ch_num}")
        content = ch.get("content", "")

        # Detect characters mentioned
        chars_mentioned = []
        for char in bible.get("characters", []):
            if char.get("name") and char["name"] in content:
                chars_mentioned.append(char["name"])

        ok = vs.index_chapter(novel_slug, ch_num, title, content, chars_mentioned)
        status = "✅" if ok else "❌"
        print(f"  {status} Ch.{ch_num}: {len(content.split())} words")

    print(f"\nDone! Indexed {len(chapters)} chapters.")

if __name__ == "__main__":
    main()