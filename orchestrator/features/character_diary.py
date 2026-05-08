#!/usr/bin/env python3
"""
#6 Character Diary - Side content where characters write diary entries.
"""
import json
from datetime import datetime
from pathlib import Path


class CharacterDiaryAgent:
    """Generates diary entries from character perspectives."""

    def __init__(self, llm_client):
        self.llm = llm_client

    def write_entry(self, character: dict, chapter_context: str, mood: str = "reflective") -> dict:
        prompt = f"""Viết một mục nhật ký (200-500 chữ) từ góc nhìn của nhân vật sau.

Tên: {character['name']}
Tính cách: {', '.join(character.get('traits', []))}
Cấp độ: {character.get('power_rank', 'unknown')}
Mối quan hệ: {json.dumps(character.get('relationships', {}), ensure_ascii=False)}

Bối cảnh chương vừa qua:
{chapter_context[:800]}

Tâm trạng hiện tại: {mood}

Yêu cầu:
- Viết bằng ngôi thứ nhất ("tôi")
- Thể hiện nội tâm thật sự, cả những suy nghĩ không nói ra
- Đề cập đến sự kiện vừa xảy ra
- Kết bằng một câu hỏi hoặc quyết tâm
- Phong cách: raw, chân thực, không hoa mỹ
"""
        content = self.llm.generate(prompt, temperature=0.85)
        return {
            "character": character["name"],
            "mood": mood,
            "content": content,
            "word_count": len(content.split()),
            "written_at": datetime.now().isoformat(),
        }

    def save_entry(self, novel_dir: Path, entry: dict, chapter_num: int):
        diary_dir = novel_dir / "diary"
        diary_dir.mkdir(exist_ok=True)
        filepath = diary_dir / f"{entry['character']}_ch{chapter_num:03d}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False, indent=2)
        return filepath
