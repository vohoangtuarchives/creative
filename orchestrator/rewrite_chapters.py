#!/usr/bin/env python3
"""Rewrite specific chapters with updated pipeline config."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from novel_pipeline import NovelPipeline
from llm_client import MultiLLMClient
from consistency_checker import ConsistencyChecker
from story_bible import StoryBible
from vector_store import NovelVectorStore
from style_fingerprint import StyleFingerprint
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

novel_dir = CONTENT_DIR / 'novels' / 'ban-truong'


def rewrite_chapter(chapter_num: int, target_words: int = 3500):
    print(f"\n=== REWRITING CHAPTER {chapter_num} ===")
    
    pipeline = NovelPipeline(novel_slug="ban-truong")
    
    # Build context
    context = pipeline.bible.get_context_for_chapter(chapter_num)
    
    # RAG
    rag_context = ""
    try:
        query = pipeline.bible.bible.get("plot_outline", {}).get("chapter_summaries", [])
        query = query[chapter_num - 1] if chapter_num <= len(query) else context[:200]
        retrieved = pipeline.vector_store.retrieve_chapters("ban-truong", query, top_k=2)
        bible_ret = pipeline.vector_store.retrieve_bible("ban-truong", query, top_k=2)
        rag_context = "\n".join([f"- Ch.{r['chapter_number']}: {r['preview'][:150]}..." for r in retrieved])
        rag_context += "\n" + "\n".join([f"- [{r['entry_type']}] {r['name']}: {r['content'][:150]}..." for r in bible_ret])
        context = context + "\n\n=== NGỮ CẢNH LIÊN QUAN ===\n" + rag_context
    except Exception as e:
        print(f"RAG warning: {e}")
    
    # Beats
    beats = pipeline.scene_generator.generate(context, chapter_num, target_words)
    print(f"Beats: {len(beats)}")
    
    # Style
    style = pipeline.style_fingerprint.get_system_addon()
    
    # Write
    print("Writing draft...")
    draft = pipeline.writer_agent.write(context, chapter_num, target_words, beats=beats, style_addon=style)
    print(f"Draft: {len(draft.split())} words")
    
    # Edit
    print("Editing...")
    world = pipeline.bible.get_context_for_chapter(chapter_num)
    edited = pipeline.editor_agent.edit(draft, world, rag_context)
    print(f"Edited: {len(edited.split())} words")
    
    # Consistency
    print("Checking consistency...")
    cc = ConsistencyChecker(MultiLLMClient())
    check = cc.check("ban-truong", chapter_num, edited, pipeline.bible.bible)
    score = check.get("total_score", 0)
    print(f"Consistency: {score}/40")
    
    # Recap
    print("Generating recap...")
    recap = pipeline.editor_agent.write_recap(edited, chapter_num)
    
    # Save
    chapter_data = {
        "chapter_number": chapter_num,
        "title": f"Chương {chapter_num}",
        "content": edited,
        "word_count": len(edited.split()),
        "recap": recap,
        "published_at": "2026-05-07T15:30:00",
        "beats": beats,
        "consistency_score": score,
        "consistency_issues": check.get("issues", []),
    }
    path = novel_dir / f"chapter_{chapter_num:03d}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(chapter_data, f, ensure_ascii=False, indent=2)
    print(f"Saved: {path}")
    
    # Index
    vs = NovelVectorStore()
    chars = [c["name"] for c in pipeline.bible.bible.get("characters", []) if c["name"] in edited]
    vs.index_chapter("ban-truong", chapter_num, chapter_data["title"], edited, chars)
    
    # Style fingerprint
    fp = StyleFingerprint(novel_dir)
    fp.add_chapter(edited)
    
    return chapter_data


if __name__ == "__main__":
    for ch in [26, 27, 28]:
        try:
            rewrite_chapter(ch)
        except Exception as e:
            print(f"ERROR rewriting Ch.{ch}: {e}")
            import traceback
            traceback.print_exc()