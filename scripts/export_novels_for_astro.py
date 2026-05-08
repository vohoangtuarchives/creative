#!/usr/bin/env python3
"""Export novels from Gel DB as JSON for Astro custom loader."""
import json
import sys
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BASE / "orchestrator"))
sys.path.insert(0, str(_BASE / "narrative"))

from db import NarrativeDB


def export():
    db = NarrativeDB()
    output = {"novels": []}

    for novel in db.get_all_novels():
        slug = novel.slug
        chapters = db.get_all_chapters(slug)
        characters = db.get_characters(slug)

        novel_data = {
            "slug": slug,
            "title": novel.title,
            "genre": novel.genre,
            "total_chapters_planned": novel.total_chapters_planned,
            "chapters_written": len(chapters),
            "status": novel.status,
            "characters": [
                {
                    "name": c.name,
                    "role": c.role,
                    "description": c.description,
                    "traits": c.core_traits,
                    "psychological_state": c.psychological_state,
                    "physical_state": c.physical_state,
                    "status": "alive" if c.is_alive else "dead",
                }
                for c in characters
            ],
            "chapters": [
                {
                    "chapter_number": c.chapter_number,
                    "title": c.title,
                    "content": c.content,
                    "word_count": c.word_count,
                    "recap": c.recap,
                    "beats": c.beats,
                    "consistency_score": c.consistency_score,
                    "dramatic_score": c.dramatic_score,
                    "status": c.status,
                }
                for c in chapters
            ],
        }
        output["novels"].append(novel_data)

    db.close()
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    export()
