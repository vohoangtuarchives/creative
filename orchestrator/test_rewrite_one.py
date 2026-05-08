#!/usr/bin/env python3
"""Test rewrite one chapter with fixed writer."""
import json, sys
from pathlib import Path
_BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BASE / "orchestrator"))

from llm_client import MultiLLMClient, LLMWrapper
from novel_agents import ChapterWriterAgent, NovelEditorAgent
from scene_beats import SceneBeatGenerator
from style_fingerprint import StyleFingerprint
from story_bible import StoryBible
from vector_store import NovelVectorStore

CH = 26
novel_dir = CONTENT_DIR / 'novels' / 'ban-truong'

print("Loading bible...", flush=True)
bible = StoryBible(novel_dir)
context = bible.get_context_for_chapter(CH)
print(f"Context: {len(context)} chars", flush=True)

# RAG
print("RAG retrieve...", flush=True)
vs = NovelVectorStore()
rag = ""
try:
    summaries = bible.bible.get("plot_outline", {}).get("chapter_summaries", [])
    query = summaries[CH-1] if CH <= len(summaries) else context[:200]
    rc = vs.retrieve_chapters("ban-truong", query, top_k=2)
    rb = vs.retrieve_bible("ban-truong", query, top_k=2)
    rag = "\n".join([f"- Ch.{r['chapter_number']}: {r['preview'][:150]}..." for r in rc])
    rag += "\n" + "\n".join([f"- [{r['entry_type']}] {r['name']}: {r['content'][:150]}..." for r in rb])
    context += "\n\n=== NGỮ CẢNH ===\n" + rag
except Exception as e:
    print(f"RAG skip: {e}", flush=True)

# Beats
print("Generating beats...", flush=True)
llm = MultiLLMClient()
beats = SceneBeatGenerator(LLMWrapper(llm, "primary")).generate(context, CH, 3500)
print(f"Beats: {len(beats)}", flush=True)

# Style
print("Loading style...", flush=True)
style = StyleFingerprint(novel_dir).get_system_addon()

# Write
print("Writing draft...", flush=True)
writer = ChapterWriterAgent(LLMWrapper(llm, "fallback"), bible=bible)
import time
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR
start = time.time()
draft = writer.write(context, CH, 3500, beats=beats, style_addon=style)
print(f"Draft: {len(draft.split())} words in {time.time()-start:.1f}s", flush=True)

# Save draft
path = novel_dir / f"chapter_{CH:03d}_draft.json"
with open(path, "w") as f:
    json.dump({"chapter_number": CH, "content": draft, "word_count": len(draft.split()), "beats": beats}, f, ensure_ascii=False, indent=2)
print(f"Saved draft: {path}", flush=True)