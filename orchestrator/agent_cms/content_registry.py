#!/usr/bin/env python3
"""
Content Registry - Central metadata store for ALL content.
Every article, chapter, media file is registered here with full audit trail.
Agents read/write to this registry instead of guessing filesystem state.
"""
import json
import sqlite3
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

from config import BASE_DIR

logger = logging.getLogger("agent_cms.registry")

REGISTRY_DB = BASE_DIR / "agent_cms.db"


class ContentRegistry:
    """Canonical source of truth for all content in the system."""

    def __init__(self, db_path: Path = None):
        self.db_path = db_path or REGISTRY_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS content_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content_id TEXT UNIQUE NOT NULL,
                    content_type TEXT NOT NULL,        -- 'article' | 'novel_chapter' | 'media'
                    slug TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT DEFAULT 'draft',       -- 'draft' | 'editing' | 'published' | 'archived'
                    source_pipeline TEXT,               -- 'blog' | 'novel'
                    word_count INTEGER DEFAULT 0,
                    file_path TEXT,
                    url_path TEXT,
                    created_by TEXT DEFAULT 'system',   -- agent name
                    published_by TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    published_at TIMESTAMP,
                    metadata_json TEXT                  -- flexible JSON storage
                );

                CREATE TABLE IF NOT EXISTS agent_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_name TEXT NOT NULL,
                    action TEXT NOT NULL,               -- 'read' | 'write' | 'edit' | 'publish' | 'delete'
                    content_id TEXT,
                    details TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS content_relations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    parent_id TEXT NOT NULL,
                    child_id TEXT NOT NULL,
                    relation_type TEXT DEFAULT 'related'  -- 'related' | 'sequel' | 'prequel' | 'spinoff'
                );

                CREATE INDEX IF NOT EXISTS idx_content_type ON content_items(content_type);
                CREATE INDEX IF NOT EXISTS idx_content_status ON content_items(status);
                CREATE INDEX IF NOT EXISTS idx_content_slug ON content_items(slug);
                CREATE INDEX IF NOT EXISTS idx_agent_actions ON agent_actions(agent_name, created_at);
            """)

    # --- Content CRUD ---
    def register(self, content_id: str, content_type: str, slug: str, title: str,
                 source_pipeline: str = "", word_count: int = 0,
                 file_path: str = "", url_path: str = "",
                 created_by: str = "system", metadata: dict = None) -> dict:
        """Register new content. Agents call this instead of writing files blindly."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO content_items
                (content_id, content_type, slug, title, source_pipeline, word_count,
                 file_path, url_path, created_by, status, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?)
            """, (content_id, content_type, slug, title, source_pipeline, word_count,
                  file_path, url_path, created_by, json.dumps(metadata or {})))
            conn.commit()
        self.log_action(created_by, "write", content_id, f"Registered {content_type}: {title}")
        logger.info(f"[REGISTRY] Registered {content_type}: {content_id}")
        return self.get(content_id)

    def update(self, content_id: str, **kwargs) -> dict:
        """Update content metadata."""
        allowed = {"title", "status", "word_count", "file_path", "url_path", "published_by", "published_at", "metadata_json"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if not updates:
            return self.get(content_id)

        sets = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [content_id]

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(f"UPDATE content_items SET {sets}, updated_at = CURRENT_TIMESTAMP WHERE content_id = ?", values)
            conn.commit()
        logger.info(f"[REGISTRY] Updated {content_id}: {updates}")
        return self.get(content_id)

    def publish(self, content_id: str, agent_name: str = "system") -> dict:
        """Mark content as published."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE content_items
                SET status = 'published', published_by = ?, published_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
                WHERE content_id = ?
            """, (agent_name, content_id))
            conn.commit()
        self.log_action(agent_name, "publish", content_id, "Content published")
        return self.get(content_id)

    def get(self, content_id: str) -> Optional[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM content_items WHERE content_id = ?", (content_id,)
            ).fetchone()
            if row:
                return dict(row)
            return None

    def find(self, content_type: str = None, status: str = None, source_pipeline: str = None,
             limit: int = 100, offset: int = 0) -> List[dict]:
        """Query content with filters."""
        conditions = []
        params = []
        if content_type:
            conditions.append("content_type = ?")
            params.append(content_type)
        if status:
            conditions.append("status = ?")
            params.append(status)
        if source_pipeline:
            conditions.append("source_pipeline = ?")
            params.append(source_pipeline)

        where = "WHERE " + " AND ".join(conditions) if conditions else ""
        sql = f"SELECT * FROM content_items {where} ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def count(self, content_type: str = None, status: str = None) -> int:
        conditions = []
        params = []
        if content_type:
            conditions.append("content_type = ?")
            params.append(content_type)
        if status:
            conditions.append("status = ?")
            params.append(status)
        where = "WHERE " + " AND ".join(conditions) if conditions else ""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(f"SELECT COUNT(*) FROM content_items {where}", params).fetchone()
            return row[0]

    # --- Agent Activity Log ---
    def log_action(self, agent_name: str, action: str, content_id: str = None, details: str = ""):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO agent_actions (agent_name, action, content_id, details) VALUES (?, ?, ?, ?)",
                (agent_name, action, content_id, details)
            )
            conn.commit()

    def get_agent_history(self, agent_name: str, limit: int = 50) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM agent_actions WHERE agent_name = ? ORDER BY created_at DESC LIMIT ?",
                (agent_name, limit)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_recent_actions(self, limit: int = 50) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM agent_actions ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # --- System Sync ---
    def sync_from_filesystem(self):
        """Scan content/ and novels/ dirs, register anything missing."""
        from config import CONTENT_DIR
        registered = 0

        # Sync articles
        for f in CONTENT_DIR.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                cid = f"article:{data.get('slug', f.stem)}"
                if not self.get(cid):
                    self.register(
                        content_id=cid,
                        content_type="article",
                        slug=data.get("slug", f.stem),
                        title=data.get("title", "Untitled"),
                        source_pipeline="blog",
                        word_count=data.get("word_count", 0),
                        file_path=str(f),
                        url_path=f"/{data.get('slug', f.stem)}.html",
                        metadata={"topic": data.get("topic"), "tags": data.get("tags", [])}
                    )
                    registered += 1
            except Exception as e:
                logger.warning(f"Failed to sync {f}: {e}")

        # Sync novel chapters
        novels_dir = CONTENT_DIR / "novels"
        if novels_dir.exists():
            for novel_dir in novels_dir.iterdir():
                if not novel_dir.is_dir():
                    continue
                for ch_file in novel_dir.glob("chapter_*.json"):
                    try:
                        data = json.loads(ch_file.read_text(encoding="utf-8"))
                        cid = f"novel:{novel_dir.name}:ch{data['chapter_number']}"
                        if not self.get(cid):
                            self.register(
                                content_id=cid,
                                content_type="novel_chapter",
                                slug=f"{novel_dir.name}/chuong-{data['chapter_number']:03d}",
                                title=data.get("title", f"Chương {data['chapter_number']}"),
                                source_pipeline="novel",
                                word_count=data.get("word_count", 0),
                                file_path=str(ch_file),
                                url_path=f"/novel/{novel_dir.name}/chuong-{data['chapter_number']:03d}.html",
                                metadata={"novel_slug": novel_dir.name, "chapter_number": data["chapter_number"]}
                            )
                            registered += 1
                    except Exception as e:
                        logger.warning(f"Failed to sync {ch_file}: {e}")

        logger.info(f"[REGISTRY] Sync complete. Registered {registered} new items.")
        return registered
