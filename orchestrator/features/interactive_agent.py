#!/usr/bin/env python3
"""
#2 Interactive Fiction - Reader voting on chapter direction.
"""
import json
from datetime import datetime
from pathlib import Path


class InteractiveAgent:
    """Manages reader choice voting for branching chapters."""

    def __init__(self, vote_dir: str = None):
        if vote_dir is None:
            from config import BASE_DIR
            vote_dir = str(BASE_DIR / "votes")
        self.vote_dir = Path(vote_dir)
        self.vote_dir.mkdir(parents=True, exist_ok=True)

    def create_poll(self, chapter_num: int, choices: list[str], duration_hours: int = 24) -> dict:
        """Create a voting poll for chapter direction."""
        poll_id = f"ch{chapter_num:03d}_poll"
        poll = {
            "poll_id": poll_id,
            "chapter": chapter_num,
            "choices": [{"id": i + 1, "text": c, "votes": 0} for i, c in enumerate(choices)],
            "created_at": datetime.now().isoformat(),
            "ends_at": (datetime.now() + __import__('datetime').timedelta(hours=duration_hours)).isoformat(),
            "status": "open",
            "total_votes": 0,
        }
        self._save_poll(poll_id, poll)
        return poll

    def vote(self, poll_id: str, choice_id: int) -> dict:
        """Record a vote."""
        poll = self._load_poll(poll_id)
        if not poll or poll["status"] != "open":
            return {"error": "Poll closed or not found"}

        for choice in poll["choices"]:
            if choice["id"] == choice_id:
                choice["votes"] += 1
                poll["total_votes"] += 1
                break

        self._save_poll(poll_id, poll)
        return poll

    def get_winner(self, poll_id: str) -> dict:
        """Get winning choice."""
        poll = self._load_poll(poll_id)
        if not poll:
            return None

        winner = max(poll["choices"], key=lambda c: c["votes"])
        return {
            "choice_id": winner["id"],
            "text": winner["text"],
            "votes": winner["votes"],
            "total_votes": poll["total_votes"],
        }

    def generate_choices(self, chapter_context: str, llm_client) -> list[str]:
        """Generate 2-3 branching choices for a chapter ending."""
        prompt = f"""Viết 2-3 lựa chọn kết thúc chương truyện. Đọc giả sẽ vote chọn hướng đi tiếp theo.

Bối cảnh chương:
{chapter_context[:500]}

Yêu cầu:
- Mỗi lựa chọn 1 câu ngắn gọn (20-40 chữ)
- Hướng đi phải KHÁC BIỆT rõ ràng
- Có hậu quả nghiêm trọng hoặc thú vị

Trả về mỗi lựa chọn trên 1 dòng, không đánh số.
"""
        result = llm_client.generate(prompt, temperature=0.9)
        choices = [line.strip() for line in result.split("\n") if line.strip() and len(line) > 10]
        return choices[:3]

    def _save_poll(self, poll_id: str, poll: dict):
        filepath = self.vote_dir / f"{poll_id}.json"
        filepath.write_text(json.dumps(poll, ensure_ascii=False, indent=2))

    def _load_poll(self, poll_id: str) -> dict:
        filepath = self.vote_dir / f"{poll_id}.json"
        if filepath.exists():
            return json.loads(filepath.read_text())
        return None
