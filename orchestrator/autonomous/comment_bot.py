#!/usr/bin/env python3
"""
Comment Engagement Bot — AI auto-reply to reader comments.
Stores comments in SQLite, generates contextual replies.
"""
import sqlite3
import re
from pathlib import Path
from datetime import datetime

from llm_client import MultiLLMClient
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

_DB_PATH = LOGS_DIR / 'comments.db'


class CommentBot:
    """Manages comments and auto-generates replies."""

    def __init__(self):
        self.db_path = _DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self.llm = MultiLLMClient()

    def _init_db(self):
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS comments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    page_path TEXT NOT NULL,
                    author TEXT,
                    email TEXT,
                    content TEXT NOT NULL,
                    created_at TEXT,
                    reply TEXT,
                    reply_at TEXT,
                    status TEXT DEFAULT 'pending'
                )
            """)
            conn.commit()

    def add_comment(self, page_path: str, content: str, author: str = "Khách", email: str = "") -> int:
        """Add a new comment from reader."""
        now = datetime.now().isoformat()
        with sqlite3.connect(str(self.db_path)) as conn:
            cur = conn.execute(
                "INSERT INTO comments (page_path, author, email, content, created_at, status) VALUES (?, ?, ?, ?, ?, 'pending')",
                (page_path, author, email, content, now),
            )
            conn.commit()
            return cur.lastrowid

    def generate_reply(self, comment: str, page_context: str = "") -> str:
        """Generate an AI reply to a comment."""
        prompt = f"""Trả lờ bình luận của độc giả một cách thân thiện, chuyên nghiệp, ngắn gọn (tối đa 3 câu).

Bình luận: "{comment}"
{"Ngữ cảnh trang: " + page_context if page_context else ""}

Yêu cầu:
- Cảm ơn hoặc đồng cảm với ý kiến reader
- Thêm 1 câu hỏi mở hoặc gợi ý để reader quay lại
- Không dùng emoji quá nhiều
- Ký tên "Tuzy Team"

Trả lờ ngay:
"""
        reply = self.llm.generate(prompt, temperature=0.7, max_tokens=300)
        # Clean up
        reply = reply.strip().strip('"')
        if not reply.endswith("Tuzy Team") and not reply.endswith("Tuzy"):
            reply += "\n\n— Tuzy Team"
        return reply

    def process_pending(self, limit: int = 10):
        """Auto-reply to pending comments."""
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM comments WHERE status = 'pending' AND reply IS NULL ORDER BY created_at LIMIT ?",
                (limit,),
            ).fetchall()

        for row in rows:
            comment_id = row["id"]
            content = row["content"]
            page = row["page_path"]
            print(f"[COMMENT BOT] Replying to comment #{comment_id} on {page}")

            reply = self.generate_reply(content, page_context=page)
            now = datetime.now().isoformat()

            with sqlite3.connect(str(self.db_path)) as conn:
                conn.execute(
                    "UPDATE comments SET reply = ?, reply_at = ?, status = 'replied' WHERE id = ?",
                    (reply, now, comment_id),
                )
                conn.commit()

            print(f"[COMMENT BOT] Reply: {reply[:80]}...")

    def get_comments(self, page_path: str = None, status: str = None):
        """Get comments (optionally filtered)."""
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM comments WHERE 1=1"
            params = []
            if page_path:
                query += " AND page_path = ?"
                params.append(page_path)
            if status:
                query += " AND status = ?"
                params.append(status)
            query += " ORDER BY created_at DESC"
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]


if __name__ == "__main__":
    bot = CommentBot()
    # Demo: add a test comment and reply
    cid = bot.add_comment("/blog/test.html", "Bài viết rất hay, mong chờ phần tiếp theo!")
    print(f"Added comment #{cid}")
    bot.process_pending(limit=1)