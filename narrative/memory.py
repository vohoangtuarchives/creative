#!/usr/bin/env python3
"""
Narrative Memory System — Character Memory + World State management.
Extracts memories from chapter text and maintains evolving state.
"""
import json
from typing import List, Dict, Optional
from dataclasses import dataclass

from db import NarrativeDB


@dataclass
class MemoryExtraction:
    character_name: str
    event_type: str  # trauma | bond | secret | loss | decision | discovery
    description: str
    emotional_weight: float
    sensory_anchor: str
    memory_type: str  # private | public | hidden


@dataclass
class WorldStateDelta:
    current_time: Optional[str]
    weather: Optional[str]
    location_changes: Dict[str, str]
    supply_changes: Dict[str, int]
    new_threats: List[str]
    new_casualties: List[str]


class CharacterMemorySystem:
    """Manages character memories across chapters."""

    def __init__(self, db: NarrativeDB, llm=None):
        self.db = db
        self.llm = llm

    def extract_from_chapter(self, novel_slug: str, chapter_num: int, chapter_text: str) -> List[MemoryExtraction]:
        """Use LLM to extract memory events from chapter text."""
        if not self.llm:
            return []

        characters = self.db.get_characters(novel_slug)
        char_names = [c.name for c in characters]

        prompt = f"""Phân tích chương truyện sau và extract các sự kiện quan trọng cho từng nhân vật.

Nhân vật cần phân tích: {', '.join(char_names)}

Nội dung chương:
{chapter_text[:4000]}

Hãy trả về JSON array, mỗi item có format:
{{
  "character_name": "Tên nhân vật",
  "event_type": "trauma|bond|secret|loss|decision|discovery",
  "description": "Mô tả ngắn gọn sự kiện",
  "emotional_weight": -0.9,
  "sensory_anchor": "chi tiết giác quan gắn với sự kiện (vd: mùi máu tanh)",
  "memory_type": "private|public|hidden"
}}

Quy tắc:
- private: chỉ nhân vật biết, không nói ra
- public: ai cũng biết
- hidden: chỉ tác giả biết, reader chưa biết
- emotional_weight: từ -1.0 (cực kỳ tiêu cực) đến +1.0 (cực kỳ tích cực)

Chỉ trả về JSON array, không giải thích gì thêm.
"""
        result = self.llm.generate(prompt, temperature=0.3, max_tokens=2000)
        try:
            data = json.loads(result.strip())
            if not isinstance(data, list):
                return []
            return [
                MemoryExtraction(
                    character_name=item.get("character_name", ""),
                    event_type=item.get("event_type", "discovery"),
                    description=item.get("description", ""),
                    emotional_weight=item.get("emotional_weight", 0.0),
                    sensory_anchor=item.get("sensory_anchor", ""),
                    memory_type=item.get("memory_type", "public"),
                )
                for item in data
                if item.get("character_name") in char_names
            ]
        except json.JSONDecodeError:
            return []

    def apply_memories(self, novel_slug: str, chapter_num: int, extractions: List[MemoryExtraction]):
        """Save extracted memories to database."""
        for ext in extractions:
            self.db.add_memory(
                novel_slug=novel_slug,
                character_name=ext.character_name,
                chapter=chapter_num,
                memory_type=ext.memory_type,
                event_type=ext.event_type,
                description=ext.description,
                emotional_weight=ext.emotional_weight,
                sensory_anchor=ext.sensory_anchor,
            )

    def check_violations(self, novel_slug: str, chapter_text: str, chapter_num: int) -> List[str]:
        """Check if chapter violates existing memories."""
        violations = []
        characters = self.db.get_characters(novel_slug)

        for char in characters:
            memories = self.db.get_memories(novel_slug, char.name)
            for mem in memories:
                if not mem.is_active:
                    continue
                # Simple heuristic: if memory description keywords appear in chapter
                # but character acts contrary to memory
                # (Full implementation would use LLM check)
                pass

        return violations


class WorldStateSystem:
    """Manages evolving world state across chapters."""

    def __init__(self, db: NarrativeDB, llm=None):
        self.db = db
        self.llm = llm

    def extract_delta(self, chapter_num: int, chapter_text: str, previous_state: Optional[Dict]) -> WorldStateDelta:
        """Extract world state changes from chapter text."""
        if not self.llm:
            return WorldStateDelta(None, None, {}, {}, [], [])

        prev_summary = json.dumps(previous_state, ensure_ascii=False)[:1000] if previous_state else "Chưa có state trước đó."

        prompt = f"""Phân tích chương truyện và extract các thay đổi về thế giới.

State trước đó:
{prev_summary}

Nội dung chương:
{chapter_text[:3000]}

Hãy trả về JSON:
{{
  "current_time": "vd: Ngày 7, rạng sáng",
  "weather": "vd: mưa phùn, 12°C",
  "location_changes": {{"sân trường": "bị cày nát"}},
  "supply_changes": {{"gạo": -5}},
  "new_threats": ["zombie ngoài cổng"],
  "new_casualties": []
}}

location_changes: chỉ ghi những địa điểm THAY ĐỔI so với trước.
supply_changes: số âm là tiêu hao, số dương là tìm thêm.
Chỉ trả về JSON.
"""
        result = self.llm.generate(prompt, temperature=0.3, max_tokens=1500)
        try:
            data = json.loads(result.strip())
            return WorldStateDelta(
                current_time=data.get("current_time"),
                weather=data.get("weather"),
                location_changes=data.get("location_changes", {}),
                supply_changes=data.get("supply_changes", {}),
                new_threats=data.get("new_threats", []),
                new_casualties=data.get("new_casualties", []),
            )
        except json.JSONDecodeError:
            return WorldStateDelta(None, None, {}, {}, [], [])

    def save_state(self, novel_slug: str, chapter_num: int, delta: WorldStateDelta):
        """Merge delta into world state and save."""
        # Get previous state
        prev = self._get_state_raw(novel_slug, chapter_num - 1)

        # Merge
        merged = {
            "current_time": delta.current_time or prev.get("current_time", ""),
            "weather": delta.weather or prev.get("weather", ""),
            "location_status": {**prev.get("location_status", {}), **delta.location_changes},
            "supply_inventory": self._merge_supplies(prev.get("supply_inventory", {}), delta.supply_changes),
            "casualty_list": list(set(prev.get("casualty_list", []) + delta.new_casualties)),
            "known_threats": list(set(prev.get("known_threats", []) + delta.new_threats)),
            "faction_relations": prev.get("faction_relations", {}),
        }

        # Save to DB (upsert)
        existing = self._get_state_raw(novel_slug, chapter_num)
        if existing:
            self.db.client.query(
                """
                UPDATE WorldState
                FILTER .novel.slug = <str>$novel_slug AND .chapter_number = <int64>$chapter
                SET {
                    current_time := <str>$time,
                    weather := <str>$weather,
                    location_status := <json>$loc,
                    supply_inventory := <json>$supp,
                    casualty_list := <json>$cas,
                    known_threats := <json>$threats,
                    faction_relations := <json>$faction
                }
                """,
                novel_slug=novel_slug, chapter=chapter_num, time=merged["current_time"],
                weather=merged["weather"], loc=json.dumps(merged["location_status"]),
                supp=json.dumps(merged["supply_inventory"]), cas=json.dumps(merged["casualty_list"]),
                threats=json.dumps(merged["known_threats"]), faction=json.dumps(merged["faction_relations"]),
            )
        else:
            self.db.client.query(
                """
                INSERT WorldState {
                    chapter_number := <int64>$chapter,
                    current_time := <str>$time,
                    weather := <str>$weather,
                    location_status := <json>$loc,
                    supply_inventory := <json>$supp,
                    casualty_list := <json>$cas,
                    known_threats := <json>$threats,
                    faction_relations := <json>$faction,
                    novel := (SELECT Novel FILTER .slug = <str>$novel_slug LIMIT 1)
                }
                """,
            chapter=chapter_num,
            time=merged["current_time"],
            weather=merged["weather"],
            loc=json.dumps(merged["location_status"]),
            supp=json.dumps(merged["supply_inventory"]),
            cas=json.dumps(merged["casualty_list"]),
            threats=json.dumps(merged["known_threats"]),
            faction=json.dumps(merged["faction_relations"]),
            novel_slug=novel_slug,
        )

    def _get_state_raw(self, novel_slug: str, chapter_num: int) -> Dict:
        if chapter_num <= 0:
            return {}
        result = self.db.client.query(
            """
            SELECT WorldState {
                current_time, weather, location_status, supply_inventory,
                casualty_list, known_threats, faction_relations
            }
            FILTER .novel.slug = <str>$novel_slug AND .chapter_number = <int64>$num
            """,
            novel_slug=novel_slug,
            num=chapter_num,
        )
        if not result:
            return {}
        r = result[0]
        return {
            "current_time": r.current_time,
            "weather": r.weather,
            "location_status": json.loads(r.location_status) if r.location_status else {},
            "supply_inventory": json.loads(r.supply_inventory) if r.supply_inventory else {},
            "casualty_list": json.loads(r.casualty_list) if r.casualty_list else [],
            "known_threats": json.loads(r.known_threats) if r.known_threats else [],
            "faction_relations": json.loads(r.faction_relations) if r.faction_relations else {},
        }

    @staticmethod
    def _merge_supplies(current: Dict, changes: Dict) -> Dict:
        merged = dict(current)
        for item, delta in changes.items():
            merged[item] = merged.get(item, 0) + delta
        return merged

    def build_world_prompt(self, novel_slug: str, chapter_num: int) -> str:
        """Build world state prompt block for writer injection."""
        state = self._get_state_raw(novel_slug, chapter_num - 1)
        if not state:
            return ""

        lines = ["=== TRẠNG THÁI THẾ GIỚI ==="]
        if state.get("current_time"):
            lines.append(f"Thời gian: {state['current_time']}")
        if state.get("weather"):
            lines.append(f"Thời tiết: {state['weather']}")

        loc = state.get("location_status", {})
        if loc:
            lines.append("\nĐịa điểm:")
            for place, status in loc.items():
                lines.append(f"• {place}: {status}")

        supp = state.get("supply_inventory", {})
        if supp:
            lines.append("\nNguồn lực:")
            for item, qty in supp.items():
                lines.append(f"• {item}: {qty}")

        threats = state.get("known_threats", [])
        if threats:
            lines.append("\nMối nguy đã biết:")
            for t in threats:
                lines.append(f"• {t}")

        return "\n".join(lines)


if __name__ == "__main__":
    db = NarrativeDB()
    cms = CharacterMemorySystem(db)
    wss = WorldStateSystem(db)
    print("Memory systems initialized.")
    db.close()
