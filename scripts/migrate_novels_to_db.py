#!/usr/bin/env python3
"""Migrate existing novel JSON files into Gel (EdgeDB) database."""
import json
import sys
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BASE / "orchestrator"))
sys.path.insert(0, str(_BASE / "narrative"))

from config import CONTENT_DIR
from db import NarrativeDB

NOVELS_DIR = CONTENT_DIR / "novels"


def migrate():
    db = NarrativeDB()
    migrated = 0

    for novel_dir in NOVELS_DIR.iterdir():
        if not novel_dir.is_dir():
            continue

        slug = novel_dir.name
        bible_path = novel_dir / "story_bible.json"
        if not bible_path.exists():
            print(f"[!] Skip {slug}: no story_bible.json")
            continue

        with open(bible_path, "r", encoding="utf-8") as f:
            bible = json.load(f)

        meta = bible.get("meta", {})
        title = meta.get("title", slug)
        genre = meta.get("genre", [])
        total = meta.get("total_chapters_planned", 30)

        # Check if novel already in DB
        existing = db.get_novel(slug)
        if existing:
            print(f"[→] Novel '{slug}' already in DB, skipping creation.")
        else:
            db.create_novel(slug, title, genre, total)
            print(f"[+] Novel created: {slug} — {title}")

        # Migrate characters
        for char in bible.get("characters", []):
            name = char.get("name", "")
            if not name:
                continue
            # Check if character exists
            chars = db.get_characters(slug)
            if any(c.name == name for c in chars):
                continue
            db.create_character(
                novel_slug=slug,
                name=name,
                role=char.get("role", "supporting"),
                description=char.get("description", ""),
                core_traits=char.get("traits", []),
            )
            print(f"  [+] Character: {name}")

        # Migrate chapters from both locations
        chapters = []
        chapters_dir = novel_dir / "chapters"
        for source_dir in [novel_dir, chapters_dir]:
            if not source_dir.exists():
                continue
            for f in source_dir.glob("chapter_*.json"):
                with open(f, "r", encoding="utf-8") as fh:
                    ch = json.load(fh)
                ch_num = ch.get("chapter_number")
                if ch_num is None:
                    continue
                # Check if chapter already in DB
                existing_ch = db.get_chapter(slug, ch_num)
                if existing_ch:
                    print(f"  [→] Chapter {ch_num} already in DB, skipping.")
                    continue
                db.create_chapter(
                    novel_slug=slug,
                    chapter_number=ch_num,
                    title=ch.get("title", f"Chương {ch_num}"),
                    content=ch.get("content", ""),
                    word_count=ch.get("word_count", 0),
                    recap=ch.get("recap", ""),
                    beats=ch.get("beats", []),
                    consistency_score=ch.get("consistency_score", 0) or 0,
                    dramatic_score=ch.get("dramatic_score", 0.0) or 0.0,
                    status="published",
                )
                print(f"  [+] Chapter {ch_num} migrated")
                migrated += 1

    db.close()
    print(f"\n=== Migration complete. {migrated} chapters migrated. ===")


if __name__ == "__main__":
    migrate()
