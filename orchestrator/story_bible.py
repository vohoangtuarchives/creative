#!/usr/bin/env python3
"""
Story Bible Manager - The "brain" that remembers everything about a novel.
Keeps track of world setting, characters, plot arcs, timeline, and power system.
Updated after every chapter to maintain consistency.
"""
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

logger = logging.getLogger("story_bible")


class StoryBible:
    """Manages the canonical source of truth for a novel's universe."""

    def __init__(self, novel_dir: Path):
        self.novel_dir = Path(novel_dir)
        self.novel_dir.mkdir(parents=True, exist_ok=True)
        self.bible_path = self.novel_dir / "story_bible.json"
        self.bible = self._load_or_create()

    def _load_or_create(self) -> dict:
        if self.bible_path.exists():
            with open(self.bible_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return self._create_blank()

    def _create_blank(self) -> dict:
        return {
            "meta": {
                "title": "",
                "slug": "",
                "genre": [],
                "total_chapters_planned": 0,
                "chapters_written": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
            },
            "world_setting": {
                "overview": "",
                "time_period": "",
                "locations": [],
                "factions": [],
                "rules": [],
            },
            "power_system": {
                "name": "",
                "overview": "",
                "ranks": [],
                "abilities": [],
                "resources": [],
            },
            "characters": [],
            "plot_outline": {
                "synopsis": "",
                "acts": [],
                "chapter_summaries": [],
            },
            "timeline": [],
            "recaps": [],
            "notes": [],
        }

    def save(self):
        self.bible["meta"]["updated_at"] = datetime.now().isoformat()
        with open(self.bible_path, "w", encoding="utf-8") as f:
            json.dump(self.bible, f, ensure_ascii=False, indent=2)
        logger.info(f"Story Bible saved: {self.bible_path}")

    # --- Meta ---
    def set_meta(self, title: str, slug: str, genre: list[str], total_chapters: int):
        self.bible["meta"].update({
            "title": title,
            "slug": slug,
            "genre": genre,
            "total_chapters_planned": total_chapters,
        })

    # --- World ---
    def set_world(self, overview: str, time_period: str, locations: list, factions: list, rules: list):
        self.bible["world_setting"] = {
            "overview": overview,
            "time_period": time_period,
            "locations": locations,
            "factions": factions,
            "rules": rules,
        }

    def add_location(self, name: str, description: str):
        self.bible["world_setting"]["locations"].append({"name": name, "description": description})

    def add_faction(self, name: str, description: str, alignment: str = "neutral"):
        self.bible["world_setting"]["factions"].append(
            {"name": name, "description": description, "alignment": alignment}
        )

    # --- Power System ---
    def set_power_system(self, name: str, overview: str, ranks: list, abilities: list, resources: list):
        self.bible["power_system"] = {
            "name": name,
            "overview": overview,
            "ranks": ranks,
            "abilities": abilities,
            "resources": resources,
        }

    # --- Characters ---
    def add_character(self, name: str, role: str, description: str, power_rank: str = "", traits: list = None, relationships: dict = None):
        char = {
            "name": name,
            "role": role,
            "description": description,
            "power_rank": power_rank,
            "traits": traits or [],
            "relationships": relationships or {},
            "status": "alive",
            "first_appearance": self.bible["meta"]["chapters_written"] + 1,
        }
        self.bible["characters"].append(char)

    def update_character(self, name: str, **kwargs):
        for char in self.bible["characters"]:
            if char["name"] == name:
                char.update(kwargs)
                break

    def get_character(self, name: str) -> Optional[dict]:
        for char in self.bible["characters"]:
            if char["name"] == name:
                return char
        return None

    # --- Plot ---
    def set_plot_outline(self, synopsis: str, acts: list, chapter_summaries: list):
        self.bible["plot_outline"] = {
            "synopsis": synopsis,
            "acts": acts,
            "chapter_summaries": chapter_summaries,
        }

    def get_chapter_summary(self, chapter_num: int) -> Optional[dict]:
        summaries = self.bible["plot_outline"]["chapter_summaries"]
        if 0 <= chapter_num - 1 < len(summaries):
            return summaries[chapter_num - 1]
        return None

    # --- Timeline & Recaps ---
    def add_timeline_event(self, chapter: int, event: str):
        self.bible["timeline"].append({"chapter": chapter, "event": event, "timestamp": datetime.now().isoformat()})

    def add_recap(self, chapter: int, summary: str):
        self.bible["recaps"].append({"chapter": chapter, "summary": summary})

    def get_last_recap(self, count: int = 3) -> str:
        recaps = self.bible["recaps"][-count:]
        if not recaps:
            return "(Chưa có chương nào trước đó)"
        return "\n".join([f"Chương {r['chapter']}: {r['summary']}" for r in recaps])

    def get_active_characters(self) -> list:
        """Return characters that are alive and have appeared."""
        return [c for c in self.bible["characters"] if c.get("status", "alive") == "alive"]

    def increment_chapter(self):
        self.bible["meta"]["chapters_written"] += 1

    def get_context_for_chapter(self, chapter_num: int) -> str:
        """Build a rich context prompt for the chapter writer."""
        summary = self.get_chapter_summary(chapter_num)
        recap = self.get_last_recap(3)
        chars = self.get_active_characters()
        power = self.bible["power_system"]
        world = self.bible["world_setting"]

        context = f"""# THÔNG TIN TIỂU THUYẾT

**Tên:** {self.bible['meta']['title']}
**Thể loại:** {', '.join(self.bible['meta']['genre'])}
**Chương hiện tại:** {chapter_num}/{self.bible['meta']['total_chapters_planned']}

## TÓM TẮT CỐT TRUYỆN
{self.bible['plot_outline']['synopsis']}

## THẾ GIỚI
{world['overview']}

## HỆ THỐNG SỨC MẠNH: {power['name']}
{power['overview']}
Các cấp bậc: {', '.join(power['ranks'])}

## NHÂN VẬT CHÍNH
"""
        for c in chars[:5]:
            desc = c.get('description') or c.get('background', '')
            rank = c.get('power_rank', '')
            context += f"- **{c['name']}** ({c['role']}): {desc} | Cấp: {rank}\n"

        # Character consistency rules
        context += """\n## LUẬT NHẤT QUÁN (KHÔNG ĐƯỢC VI PHẠM)
"""
        for c in chars[:3]:
            gender = c.get('gender', 'nam' if 'nam' in c.get('description', '').lower() else 'nữ')
            traits = ', '.join(c.get('traits', []))
            context += f"- **{c['name']}** là {gender}. Tính cách: {traits}.\n"
        
        context += f"""
## TÓM TẮT CÁC CHƯƠNG TRƯỚC
{recap}

## NỘI DUNG CHƯƠNG NÀY
Tóm tắt: {summary['summary'] if summary else '(Chưa có outline)'}
Mục tiêu: {summary['objectives'] if summary and 'objectives' in summary else ''}
Cao trào: {summary['climax'] if summary and 'climax' in summary else ''}
"""
        return context
