#!/usr/bin/env python3
"""
Narrative DB — Gel (EdgeDB) client wrapper.
Handles: novels, characters, memories, chapters, world states, quality reports.
"""
import json
import os
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

import gel

DSN = os.getenv("NARRATIVE_DSN", "gel://localhost:5656/main?tls_security=insecure")


@dataclass
class Novel:
    id: str
    slug: str
    title: str
    genre: List[str]
    total_chapters_planned: int
    status: str
    template_id: Optional[str] = None


@dataclass
class Character:
    id: str
    name: str
    role: str
    description: str
    core_traits: List[str]
    psychological_state: str
    physical_state: str
    is_alive: bool


@dataclass
class CharacterMemory:
    id: str
    chapter_created: int
    memory_type: str
    event_type: str
    description: str
    emotional_weight: float
    sensory_anchor: str
    is_active: bool


@dataclass
class Chapter:
    id: str
    chapter_number: int
    title: str
    content: str
    word_count: int
    recap: str
    beats: List[Dict]
    consistency_score: int
    dramatic_score: float
    status: str


class NarrativeDB:
    """Gel database client for Narrative."""

    def __init__(self, dsn: str = DSN):
        self.client = gel.create_client(dsn=dsn)

    # ── Novels ──
    def create_novel(self, slug: str, title: str, genre: List[str], total_chapters: int = 300, template_id: Optional[str] = None) -> Novel:
        if template_id:
            result = self.client.query(
                """
                SELECT (INSERT Novel {
                    slug := <str>$slug,
                    title := <str>$title,
                    genre := <array<str>>$genre,
                    total_chapters_planned := <int64>$total,
                    template := (SELECT WorldTemplate FILTER .template_id = <str>$tpl_id LIMIT 1)
                }) {
                    id, slug, title, genre, total_chapters_planned, status
                }
                """,
                slug=slug, title=title, genre=genre, total=total_chapters, tpl_id=template_id,
            )
        else:
            result = self.client.query(
                """
                SELECT (INSERT Novel {
                    slug := <str>$slug,
                    title := <str>$title,
                    genre := <array<str>>$genre,
                    total_chapters_planned := <int64>$total
                }) {
                    id, slug, title, genre, total_chapters_planned, status,
                }
                """,
                slug=slug, title=title, genre=genre, total=total_chapters,
            )
        r = result[0]
        return Novel(
            id=str(r.id), slug=r.slug, title=r.title, genre=r.genre,
            total_chapters_planned=r.total_chapters_planned, status=r.status,
            template_id=None,
        )

    def get_novel(self, slug: str) -> Optional[Novel]:
        result = self.client.query(
            "SELECT Novel { id, slug, title, genre, total_chapters_planned, status } FILTER .slug = <str>$slug",
            slug=slug,
        )
        if not result:
            return None
        r = result[0]
        return Novel(
            id=str(r.id), slug=r.slug, title=r.title, genre=r.genre,
            total_chapters_planned=r.total_chapters_planned, status=r.status,
            template_id=None,
        )

    # ── Characters ──
    def create_character(self, novel_slug: str, name: str, role: str = "supporting", description: str = "", core_traits: Optional[List[str]] = None) -> Character:
        result = self.client.query(
            """
            SELECT (INSERT Character {
                name := <str>$name,
                role := <str>$role,
                description := <str>$description,
                core_traits := <json>$traits,
                novel := (SELECT Novel FILTER .slug = <str>$novel_slug LIMIT 1)
            }) {
                id, name, role, description, core_traits,
                psychological_state, physical_state, is_alive
            }
            """,
            name=name, role=role, description=description,
            traits=json.dumps(core_traits or []), novel_slug=novel_slug,
        )
        r = result[0]
        return Character(
            id=str(r.id), name=r.name, role=r.role, description=r.description,
            core_traits=json.loads(r.core_traits) if r.core_traits else [],
            psychological_state=r.psychological_state,
            physical_state=r.physical_state, is_alive=r.is_alive,
        )

    def get_characters(self, novel_slug: str) -> List[Character]:
        result = self.client.query(
            """
            SELECT Character {
                id, name, role, description, core_traits,
                psychological_state, physical_state, is_alive
            }
            FILTER .novel.slug = <str>$novel_slug
            """,
            novel_slug=novel_slug,
        )
        return [
            Character(
                id=str(r.id), name=r.name, role=r.role, description=r.description,
                core_traits=json.loads(r.core_traits) if r.core_traits else [],
                psychological_state=r.psychological_state,
                physical_state=r.physical_state, is_alive=r.is_alive,
            )
            for r in result
        ]

    # ── Character Memories ──
    def add_memory(self, novel_slug: str, character_name: str, chapter: int, memory_type: str, event_type: str, description: str, emotional_weight: float = 0.0, sensory_anchor: str = "") -> CharacterMemory:
        result = self.client.query(
            """
            SELECT (INSERT CharacterMemory {
                chapter_created := <int64>$chapter,
                memory_type := <str>$mtype,
                event_type := <str>$etype,
                description := <str>$desc,
                emotional_weight := <float64>$weight,
                sensory_anchor := <str>$anchor,
                character := (
                    SELECT Character
                    FILTER .novel.slug = <str>$novel_slug AND .name = <str>$char_name
                    LIMIT 1
                )
            }) {
                id, chapter_created, memory_type, event_type, description,
                emotional_weight, sensory_anchor, is_active
            }
            """,
            chapter=chapter, mtype=memory_type, etype=event_type, desc=description,
            weight=emotional_weight, anchor=sensory_anchor,
            novel_slug=novel_slug, char_name=character_name,
        )
        r = result[0]
        return CharacterMemory(
            id=str(r.id), chapter_created=r.chapter_created,
            memory_type=r.memory_type, event_type=r.event_type,
            description=r.description, emotional_weight=r.emotional_weight,
            sensory_anchor=r.sensory_anchor, is_active=r.is_active,
        )

    def get_memories(self, novel_slug: str, character_name: str, memory_type: Optional[str] = None) -> List[CharacterMemory]:
        if memory_type:
            result = self.client.query(
                """
                SELECT CharacterMemory {
                    id, chapter_created, memory_type, event_type, description,
                    emotional_weight, sensory_anchor, is_active
                }
                FILTER .character.novel.slug = <str>$novel_slug
                AND .character.name = <str>$char_name
                AND .memory_type = <str>$mtype
                ORDER BY .chapter_created DESC
                """,
                novel_slug=novel_slug, char_name=character_name, mtype=memory_type,
            )
        else:
            result = self.client.query(
                """
                SELECT CharacterMemory {
                    id, chapter_created, memory_type, event_type, description,
                    emotional_weight, sensory_anchor, is_active
                }
                FILTER .character.novel.slug = <str>$novel_slug
                AND .character.name = <str>$char_name
                ORDER BY .chapter_created DESC
                """,
                novel_slug=novel_slug, char_name=character_name,
            )
        return [
            CharacterMemory(
                id=str(r.id), chapter_created=r.chapter_created,
                memory_type=r.memory_type, event_type=r.event_type,
                description=r.description, emotional_weight=r.emotional_weight,
                sensory_anchor=r.sensory_anchor, is_active=r.is_active,
            )
            for r in result
        ]

    def build_memory_prompt(self, novel_slug: str, character_name: str) -> str:
        priv = self.get_memories(novel_slug, character_name, "private")
        pub = self.get_memories(novel_slug, character_name, "public")
        hid = self.get_memories(novel_slug, character_name, "hidden")

        lines = [f"=== KÝ ỨC [{character_name}] ==="]
        if pub:
            lines.append("\n[Những điều mọi người biết:]")
            for m in pub[:5]:
                lines.append(f"• Ch.{m.chapter_created}: {m.description}")
        if priv:
            lines.append("\n[Những điều chỉ {name} biết:]")
            for m in priv[:5]:
                lines.append(f"• Ch.{m.chapter_created}: {m.description}")
        if hid:
            lines.append("\n[Bí mật (chỉ tác giả biết, reader không):]")
            for m in hid[:3]:
                lines.append(f"• Ch.{m.chapter_created}: {m.description}")
        return "\n".join(lines)

    # ── Chapters ──
    def create_chapter(self, novel_slug: str, chapter_number: int, title: str, content: str, word_count: int, recap: str = "", beats: Optional[List[Dict]] = None, consistency_score: int = 0, dramatic_score: float = 0.0, status: str = "draft") -> Chapter:
        result = self.client.query(
            """
            SELECT (INSERT Chapter {
                chapter_number := <int64>$num,
                title := <str>$title,
                content := <str>$content,
                word_count := <int64>$wc,
                recap := <str>$recap,
                beats := <json>$beats,
                consistency_score := <int64>$cs,
                dramatic_score := <float64>$ds,
                status := <str>$status,
                novel := (SELECT Novel FILTER .slug = <str>$novel_slug LIMIT 1)
            }) {
                id, chapter_number, title, content, word_count, recap,
                beats, consistency_score, dramatic_score, status
            }
            """,
            num=chapter_number, title=title, content=content, wc=word_count,
            recap=recap, beats=json.dumps(beats or []), cs=consistency_score,
            ds=dramatic_score, status=status, novel_slug=novel_slug,
        )
        r = result[0]
        return Chapter(
            id=str(r.id), chapter_number=r.chapter_number, title=r.title,
            content=r.content, word_count=r.word_count, recap=r.recap,
            beats=json.loads(r.beats) if r.beats else [],
            consistency_score=r.consistency_score,
            dramatic_score=r.dramatic_score, status=r.status,
        )

    def upsert_chapter(self, novel_slug: str, chapter_number: int, title: str, content: str, word_count: int, recap: str = "", beats: Optional[List[Dict]] = None, consistency_score: int = 0, dramatic_score: float = 0.0, status: str = "draft") -> Chapter:
        """Update existing chapter or create new one."""
        existing = self.get_chapter(novel_slug, chapter_number)
        if existing:
            result = self.client.query(
                """
                SELECT (UPDATE Chapter
                FILTER .novel.slug = <str>$novel_slug AND .chapter_number = <int64>$num
                SET {
                    title := <str>$title,
                    content := <str>$content,
                    word_count := <int64>$wc,
                    recap := <str>$recap,
                    beats := <json>$beats,
                    consistency_score := <int64>$cs,
                    dramatic_score := <float64>$ds,
                    status := <str>$status
                }) {
                    id, chapter_number, title, content, word_count, recap,
                    beats, consistency_score, dramatic_score, status
                }
                """,
                num=chapter_number, title=title, content=content, wc=word_count,
                recap=recap, beats=json.dumps(beats or []), cs=consistency_score,
                ds=dramatic_score, status=status, novel_slug=novel_slug,
            )
        else:
            result = self.client.query(
                """
                SELECT (INSERT Chapter {
                    chapter_number := <int64>$num,
                    title := <str>$title,
                    content := <str>$content,
                    word_count := <int64>$wc,
                    recap := <str>$recap,
                    beats := <json>$beats,
                    consistency_score := <int64>$cs,
                    dramatic_score := <float64>$ds,
                    status := <str>$status,
                    novel := (SELECT Novel FILTER .slug = <str>$novel_slug LIMIT 1)
                }) {
                    id, chapter_number, title, content, word_count, recap,
                    beats, consistency_score, dramatic_score, status
                }
                """,
                num=chapter_number, title=title, content=content, wc=word_count,
                recap=recap, beats=json.dumps(beats or []), cs=consistency_score,
                ds=dramatic_score, status=status, novel_slug=novel_slug,
            )
        r = result[0]
        return Chapter(
            id=str(r.id), chapter_number=r.chapter_number, title=r.title,
            content=r.content, word_count=r.word_count, recap=r.recap,
            beats=json.loads(r.beats) if r.beats else [],
            consistency_score=r.consistency_score,
            dramatic_score=r.dramatic_score, status=r.status,
        )

    def get_chapter(self, novel_slug: str, chapter_number: int) -> Optional[Chapter]:
        result = self.client.query(
            """
            SELECT Chapter {
                id, chapter_number, title, content, word_count, recap,
                beats, consistency_score, dramatic_score, status
            }
            FILTER .novel.slug = <str>$novel_slug AND .chapter_number = <int64>$num
            """,
            novel_slug=novel_slug, num=chapter_number,
        )
        if not result:
            return None
        r = result[0]
        return Chapter(
            id=str(r.id), chapter_number=r.chapter_number, title=r.title,
            content=r.content, word_count=r.word_count, recap=r.recap,
            beats=json.loads(r.beats) if r.beats else [],
            consistency_score=r.consistency_score,
            dramatic_score=r.dramatic_score, status=r.status,
        )

    def get_latest_chapter_number(self, novel_slug: str) -> int:
        result = self.client.query(
            "SELECT max(Chapter.chapter_number FILTER Chapter.novel.slug = <str>$novel_slug)",
            novel_slug=novel_slug,
        )
        return result[0] or 0

    def get_all_novels(self) -> List[Novel]:
        result = self.client.query(
            """
            SELECT Novel {
                id, slug, title, genre, total_chapters_planned, status
            }
            """
        )
        return [
            Novel(
                id=str(r.id), slug=r.slug, title=r.title, genre=r.genre,
                total_chapters_planned=r.total_chapters_planned, status=r.status,
                template_id=None,
            )
            for r in result
        ]

    def get_all_chapters(self, novel_slug: str) -> List[Chapter]:
        result = self.client.query(
            """
            SELECT Chapter {
                id, chapter_number, title, content, word_count, recap,
                beats, consistency_score, dramatic_score, status
            }
            FILTER .novel.slug = <str>$novel_slug
            ORDER BY .chapter_number ASC
            """,
            novel_slug=novel_slug,
        )
        return [
            Chapter(
                id=str(r.id), chapter_number=r.chapter_number, title=r.title,
                content=r.content, word_count=r.word_count, recap=r.recap,
                beats=json.loads(r.beats) if r.beats else [],
                consistency_score=r.consistency_score,
                dramatic_score=r.dramatic_score, status=r.status,
            )
            for r in result
        ]

    def update_novel_status(self, novel_slug: str, status: str):
        self.client.query(
            """
            UPDATE Novel
            FILTER .slug = <str>$slug
            SET { status := <str>$status }
            """,
            slug=novel_slug, status=status,
        )

    # ── Reader ──
    def get_or_create_reader(self, anonymous_id: str) -> Dict[str, Any]:
        result = self.client.query(
            """
            SELECT (
                INSERT Reader {
                    anonymous_id := <str>$aid,
                }
                UNLESS CONFLICT ON .anonymous_id
                ELSE (SELECT Reader)
            ) { id, anonymous_id, created_at }
            """,
            aid=anonymous_id,
        )
        if not result:
            return {}
        r = result[0]
        return {"id": str(r.id), "anonymous_id": r.anonymous_id, "created_at": r.created_at}

    def update_reader_preferences(self, reader_id: str, preferences: Dict[str, Any]):
        self.client.query(
            """
            UPDATE Reader
            FILTER .id = <uuid>$rid
            SET { preferences := <json>$prefs }
            """,
            rid=reader_id, prefs=str(preferences).replace("'", '"'),
        )

    def get_reader_preferences(self, reader_id: str) -> Optional[Dict[str, Any]]:
        result = self.client.query(
            """
            SELECT Reader {
                preferences,
            }
            FILTER .id = <uuid>$rid
            """,
            rid=reader_id,
        )
        if result and result[0] and result[0].preferences:
            import json
            return json.loads(str(result[0].preferences))
        return None

    # ── Reading Progress ──
    def track_reading_progress(self, reader_id: str, novel_slug: str, chapter_number: int):
        self.client.query(
            """
            WITH
                reader := (SELECT Reader FILTER .id = <uuid>$rid),
                novel := (SELECT Novel FILTER .slug = <str>$slug)
            INSERT ReadingProgress {
                reader := reader,
                novel := novel,
                chapter_number := <int64>$ch,
                read_count := 1,
            }
            UNLESS CONFLICT ON ((.novel, .chapter_number, .reader))
            ELSE (
                UPDATE ReadingProgress
                SET { read_count := .read_count + 1, last_read_at := datetime_current() }
            )
            """,
            rid=reader_id, slug=novel_slug, ch=chapter_number,
        )

    def get_reading_progress(self, reader_id: str, novel_slug: str) -> List[int]:
        result = self.client.query(
            """
            SELECT (
                SELECT ReadingProgress {
                    chapter_number,
                }
                FILTER .reader.id = <uuid>$rid AND .novel.slug = <str>$slug
                ORDER BY .chapter_number
            ).chapter_number
            """,
            rid=reader_id, slug=novel_slug,
        )
        return [int(r) for r in result]

    # ── Comments ──
    def create_comment(self, reader_id: str, novel_slug: str, chapter_number: int, paragraph_index: int, text: str, author_name: str = "Độc giả") -> Dict[str, Any]:
        result = self.client.query(
            """
            WITH
                reader := (SELECT Reader FILTER .id = <uuid>$rid),
                novel := (SELECT Novel FILTER .slug = <str>$slug),
                chapter := (SELECT Chapter FILTER .novel.slug = <str>$slug AND .chapter_number = <int64>$ch)
            INSERT Comment {
                reader := reader,
                novel := novel,
                chapter := chapter,
                paragraph_index := <int64>$para,
                text := <str>$text,
                author_name := <str>$author,
            } {
                id, text, author_name, paragraph_index, created_at
            }
            """,
            rid=reader_id, slug=novel_slug, ch=chapter_number, para=paragraph_index, text=text, author=author_name,
        )
        if not result:
            return {}
        r = result[0]
        return {"id": str(r.id), "text": r.text, "author_name": r.author_name, "paragraph_index": r.paragraph_index, "created_at": r.created_at}

    def get_comments(self, novel_slug: str, chapter_number: int) -> List[Dict[str, Any]]:
        result = self.client.query(
            """
            SELECT Comment {
                id, text, author_name, paragraph_index, created_at,
                reader := .reader { anonymous_id },
            }
            FILTER .novel.slug = <str>$slug AND .chapter.chapter_number = <int64>$ch
            ORDER BY .created_at DESC
            """,
            slug=novel_slug, ch=chapter_number,
        )
        return [{"id": str(r.id), "text": r.text, "author_name": r.author_name, "paragraph_index": r.paragraph_index, "created_at": r.created_at, "reader": {"anonymous_id": r.reader.anonymous_id}} for r in result]

    def get_recent_comments(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent comments across all novels for community feed."""
        result = self.client.query(
            """
            SELECT Comment {
                id, text, author_name, paragraph_index, created_at,
                novel := .novel { slug, title },
                chapter := .chapter { chapter_number, title },
                reader := .reader { anonymous_id },
            }
            ORDER BY .created_at DESC
            LIMIT <int64>$limit
            """,
            limit=limit,
        )
        return [
            {
                "id": str(r.id),
                "text": r.text,
                "author_name": r.author_name,
                "paragraph_index": r.paragraph_index,
                "created_at": r.created_at,
                "novel_slug": r.novel.slug,
                "novel_title": r.novel.title,
                "chapter_number": r.chapter.chapter_number,
                "chapter_title": r.chapter.title,
                "reader": {"anonymous_id": r.reader.anonymous_id},
            }
            for r in result
        ]

    # ── Reactions ──
    def toggle_reaction(self, reader_id: str, novel_slug: str, chapter_number: int, paragraph_index: int, emoji: str):
        """Toggle reaction. Returns True if added, False if removed."""
        # Check existing
        existing = self.client.query(
            """
            SELECT Reaction {
                id,
            }
            FILTER .reader.id = <uuid>$rid
                AND .novel.slug = <str>$slug
                AND .chapter.chapter_number = <int64>$ch
                AND .paragraph_index = <int64>$para
                AND .emoji = <str>$emoji
            """,
            rid=reader_id, slug=novel_slug, ch=chapter_number, para=paragraph_index, emoji=emoji,
        )
        if existing:
            self.client.query(
                "DELETE Reaction FILTER .id = <uuid>$id",
                id=str(existing[0].id),
            )
            return False
        else:
            self.client.query(
                """
                WITH
                    reader := (SELECT Reader FILTER .id = <uuid>$rid),
                    novel := (SELECT Novel FILTER .slug = <str>$slug),
                    chapter := (SELECT Chapter FILTER .novel.slug = <str>$slug AND .chapter_number = <int64>$ch)
                INSERT Reaction {
                    reader := reader,
                    novel := novel,
                    chapter := chapter,
                    paragraph_index := <int64>$para,
                    emoji := <str>$emoji,
                }
                """,
                rid=reader_id, slug=novel_slug, ch=chapter_number, para=paragraph_index, emoji=emoji,
            )
            return True

    def get_reactions(self, novel_slug: str, chapter_number: int) -> List[Dict[str, Any]]:
        result = self.client.query(
            """
            SELECT Reaction {
                id, emoji, paragraph_index,
                reader := .reader { anonymous_id },
            }
            FILTER .novel.slug = <str>$slug AND .chapter.chapter_number = <int64>$ch
            """,
            slug=novel_slug, ch=chapter_number,
        )
        return [{"id": str(r.id), "emoji": r.emoji, "paragraph_index": r.paragraph_index, "reader": {"anonymous_id": r.reader.anonymous_id}} for r in result]

    # ── Bookmarks ──
    def add_bookmark(self, reader_id: str, novel_slug: str, status: str = "reading"):
        self.client.query(
            """
            WITH
                reader := (SELECT Reader FILTER .id = <uuid>$rid),
                novel := (SELECT Novel FILTER .slug = <str>$slug)
            INSERT Bookmark {
                reader := reader,
                novel := novel,
                status := <str>$status,
            }
            UNLESS CONFLICT ON ((.novel, .reader))
            ELSE (
                UPDATE Bookmark SET { status := <str>$status }
            )
            """,
            rid=reader_id, slug=novel_slug, status=status,
        )

    def remove_bookmark(self, reader_id: str, novel_slug: str):
        self.client.query(
            """
            DELETE Bookmark
            FILTER .reader.id = <uuid>$rid AND .novel.slug = <str>$slug
            """,
            rid=reader_id, slug=novel_slug,
        )

    def get_bookmarks(self, reader_id: str) -> List[Dict[str, Any]]:
        result = self.client.query(
            """
            SELECT Bookmark {
                id, status, created_at,
                novel := .novel { slug, title, genre, total_chapters_planned },
            }
            FILTER .reader.id = <uuid>$rid
            ORDER BY .created_at DESC
            """,
            rid=reader_id,
        )
        return [{"id": str(r.id), "status": r.status, "created_at": r.created_at, "novel": {"slug": r.novel.slug, "title": r.novel.title, "genre": list(r.novel.genre), "total_chapters_planned": r.novel.total_chapters_planned}} for r in result]

    # ── Notifications ──
    def create_notification(self, reader_id: str, novel_slug: str, type: str, message: str, link_url: str = ""):
        self.client.query(
            """
            WITH
                reader := (SELECT Reader FILTER .id = <uuid>$rid),
                novel := (SELECT Novel FILTER .slug = <str>$slug)
            INSERT Notification {
                reader := reader,
                novel := novel,
                type := <str>$type,
                message := <str>$message,
                link_url := <str>$link,
            }
            """,
            rid=reader_id, slug=novel_slug, type=type, message=message, link=link_url,
        )

    def get_notifications(self, reader_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        result = self.client.query(
            """
            SELECT Notification {
                id, type, message, is_read, link_url, created_at,
                novel := .novel { slug, title },
            }
            FILTER .reader.id = <uuid>$rid
            ORDER BY .created_at DESC
            LIMIT <int64>$limit
            """,
            rid=reader_id, limit=limit,
        )
        return [{"id": str(r.id), "type": r.type, "message": r.message, "is_read": r.is_read, "link_url": r.link_url, "created_at": r.created_at, "novel": {"slug": r.novel.slug, "title": r.novel.title}} for r in result]

    def mark_notification_read(self, notification_id: str):
        self.client.query(
            """
            UPDATE Notification
            FILTER .id = <uuid>$id
            SET { is_read := true }
            """,
            id=notification_id,
        )

    # ── Search ──
    def search_novels(self, query: str, limit: int = 20) -> List[Novel]:
        q = query.lower()
        result = self.client.query(
            """
            SELECT Novel {
                slug, title, genre, total_chapters_planned, status,
                characters := .characters { name, role, description },
                chapters := .chapters { chapter_number, title, word_count },
            }
            FILTER contains(str_lower(.title), <str>$q)
                OR contains(str_lower(array_join(.genre, " ")), <str>$q)
                OR exists(.characters FILTER contains(str_lower(.name), <str>$q))
                OR exists(.chapters FILTER contains(str_lower(.title), <str>$q))
                OR exists(.chapters FILTER contains(str_lower(.content), <str>$q))
            LIMIT <int64>$limit
            """,
            q=q, limit=limit,
        )
        return [Novel(
            id=str(r.id),
            slug=r.slug,
            title=r.title,
            genre=list(r.genre),
            total_chapters_planned=r.total_chapters_planned,
            status=r.status,
        ) for r in result]

    # ── AI Assistant ──
    def get_chapter_summary(self, novel_slug: str, chapter_number: int) -> Optional[str]:
        result = self.client.query(
            """
            SELECT Chapter.recap
            FILTER .novel.slug = <str>$slug AND .chapter_number = <int64>$ch
            """,
            slug=novel_slug, ch=chapter_number,
        )
        return str(result[0]) if result else None

    def get_character_recap(self, novel_slug: str, character_name: str) -> str:
        return self.build_memory_prompt(novel_slug, character_name)

    def get_rankings(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get novels ranked by total read count."""
        result = self.client.query(
            """
            SELECT Novel {
                slug,
                title,
                genre,
                total_chapters_planned,
                status,
                chapters := .<novel[is Chapter] {
                    chapter_number,
                    title,
                    word_count,
                },
            }
            """
        )
        novels = []
        for n in result:
            # Count total reads for this novel
            reads = self.client.query(
                """
                SELECT count((
                    SELECT ReadingProgress
                    FILTER .novel.slug = <str>$slug
                ))
                """,
                slug=n.slug,
            )
            total_reads = reads[0] if reads else 0
            novels.append({
                "slug": n.slug,
                "title": n.title,
                "genre": n.genre,
                "total_chapters_planned": n.total_chapters_planned,
                "chapters_written": len(n.chapters),
                "status": n.status,
                "total_reads": total_reads,
            })
        novels.sort(key=lambda x: x["total_reads"], reverse=True)
        return novels[:limit]

    def get_reader_history(self, reader_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get reading history for a reader."""
        result = self.client.query(
            """
            SELECT ReadingProgress {
                chapter_number,
                last_read_at,
                read_count,
                novel := .novel {
                    slug,
                    title,
                },
            }
            FILTER .reader.id = <uuid>$rid
            ORDER BY .last_read_at DESC
            LIMIT <int64>$limit
            """,
            rid=reader_id, limit=limit,
        )
        return [
            {
                "novel_slug": r.novel.slug,
                "novel_title": r.novel.title,
                "chapter_number": r.chapter_number,
                "timestamp": str(r.last_read_at),
                "read_count": r.read_count,
            }
            for r in result
        ]

    def get_daily_reads(self, days: int = 7) -> List[Dict[str, Any]]:
        """Get daily read counts for the last N days."""
        from collections import defaultdict
        from datetime import datetime, timedelta, timezone
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = self.client.query(
            """
            SELECT ReadingProgress {
                last_read_at,
                read_count,
            }
            FILTER .last_read_at >= <datetime>$cutoff
            """,
            cutoff=cutoff,
        )
        daily = defaultdict(int)
        for r in result:
            date_key = str(r.last_read_at).split("T")[0]
            daily[date_key] += r.read_count or 1
        return [{"date": d, "count": c} for d, c in sorted(daily.items())]

    def get_novels_by_slugs(self, slugs: List[str]) -> List[Dict[str, Any]]:
        """Get novel details for a list of slugs."""
        result = self.client.query(
            """
            SELECT Novel {
                slug,
                title,
                genre,
                total_chapters_planned,
                status,
            }
            FILTER .slug IN array_unpack(<array<str>>$slugs)
            """,
            slugs=slugs,
        )
        novels = []
        for n in result:
            chapters = self.get_all_chapters(n.slug)
            novels.append({
                "slug": n.slug,
                "title": n.title,
                "genre": n.genre,
                "total_chapters_planned": n.total_chapters_planned,
                "chapters_written": len(chapters),
                "status": n.status,
            })
        return novels

    def close(self):
        self.client.close()


if __name__ == "__main__":
    db = NarrativeDB()
    print("NarrativeDB connected.")
    db.close()
