#!/usr/bin/env python3
"""
Narrative API — FastAPI server for reading features.
Exposes: reader tracking, comments, reactions, bookmarks, notifications, search, AI assistant.
"""
import os
import uuid
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import time
from collections import defaultdict

from db import NarrativeDB

# ── Rate Limiting ──
class RateLimiter:
    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        self.requests = defaultdict(list)

    def is_allowed(self, key: str) -> bool:
        now = time.time()
        window = 60  # 1 minute
        self.requests[key] = [t for t in self.requests[key] if now - t < window]
        if len(self.requests[key]) >= self.requests_per_minute:
            return False
        self.requests[key].append(now)
        return True

rate_limiter = RateLimiter(requests_per_minute=60)

DB_DSN = os.getenv("NARRATIVE_DSN", "gel://localhost:5656/main?tls_security=insecure")

# Global DB instance
db: Optional[NarrativeDB] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db
    db = NarrativeDB(dsn=DB_DSN)
    yield
    db.close()


app = FastAPI(title="Creative House API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting middleware
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        client_ip = request.headers.get("x-forwarded-for", request.client.host)
        if not rate_limiter.is_allowed(client_ip):
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again later."}
            )
    return await call_next(request)


# ── Helpers ──
def get_reader_id(x_reader_id: Optional[str] = Header(None)) -> str:
    """Get or create anonymous reader ID from header."""
    if x_reader_id:
        return x_reader_id
    # Generate new anonymous ID
    return str(uuid.uuid4())


# ── Reader ──
class UpdatePreferencesRequest(BaseModel):
    preferences: Dict[str, Any]

@app.post("/api/reader")
def create_or_get_reader(x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    return {**reader, "anonymous_id": reader_id}


@app.post("/api/reader/preferences")
def update_preferences(req: UpdatePreferencesRequest, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    db.update_reader_preferences(str(reader["id"]), req.preferences)
    return {"ok": True}


@app.get("/api/reader/preferences")
def get_preferences(x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    prefs = db.get_reader_preferences(str(reader["id"]))
    return {"preferences": prefs}


# ── Reading Progress ──
class TrackProgressRequest(BaseModel):
    novel_slug: str
    chapter_number: int


@app.post("/api/reading-progress")
def track_progress(req: TrackProgressRequest, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    # Ensure reader exists
    reader = db.get_or_create_reader(reader_id)
    db.track_reading_progress(str(reader["id"]), req.novel_slug, req.chapter_number)
    return {"ok": True}


@app.get("/api/reading-progress/{novel_slug}")
def get_progress(novel_slug: str, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    chapters = db.get_reading_progress(str(reader["id"]), novel_slug)
    return {"novel_slug": novel_slug, "chapters_read": chapters}


# ── Comments ──
class CreateCommentRequest(BaseModel):
    novel_slug: str
    chapter_number: int
    paragraph_index: int
    text: str
    author_name: str = "Độc giả"


@app.post("/api/comments")
def create_comment(req: CreateCommentRequest, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    comment = db.create_comment(
        str(reader["id"]), req.novel_slug, req.chapter_number,
        req.paragraph_index, req.text, req.author_name
    )
    return comment


@app.get("/api/comments")
def get_comments(novel_slug: str, chapter_number: int):
    comments = db.get_comments(novel_slug, chapter_number)
    return {"comments": comments}


@app.get("/api/comments/recent")
def get_recent_comments(limit: int = 50):
    comments = db.get_recent_comments(limit)
    return {"comments": comments}


# ── Reactions ──
class ToggleReactionRequest(BaseModel):
    novel_slug: str
    chapter_number: int
    paragraph_index: int
    emoji: str


@app.post("/api/reactions")
def toggle_reaction(req: ToggleReactionRequest, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    added = db.toggle_reaction(
        str(reader["id"]), req.novel_slug, req.chapter_number,
        req.paragraph_index, req.emoji
    )
    return {"added": added}


@app.get("/api/reactions")
def get_reactions(novel_slug: str, chapter_number: int):
    reactions = db.get_reactions(novel_slug, chapter_number)
    return {"reactions": reactions}


# ── Bookmarks ──
class BookmarkRequest(BaseModel):
    novel_slug: str
    status: str = "reading"


@app.post("/api/bookmarks")
def add_bookmark(req: BookmarkRequest, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    db.add_bookmark(str(reader["id"]), req.novel_slug, req.status)
    return {"ok": True}


@app.delete("/api/bookmarks/{novel_slug}")
def remove_bookmark(novel_slug: str, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    db.remove_bookmark(str(reader["id"]), novel_slug)
    return {"ok": True}


@app.get("/api/bookmarks")
def get_bookmarks(x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    bookmarks = db.get_bookmarks(str(reader["id"]))
    return {"bookmarks": bookmarks}


# ── Notifications ──
@app.get("/api/notifications")
def get_notifications(x_reader_id: Optional[str] = Header(None), limit: int = 50):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    notifications = db.get_notifications(str(reader["id"]), limit)
    return {"notifications": notifications}


@app.post("/api/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str):
    db.mark_notification_read(notification_id)
    return {"ok": True}


# ── Search ──
@app.get("/api/search")
def search_novels(q: str, limit: int = 20):
    novels = db.search_novels(q, limit)
    return {"novels": [n.__dict__ for n in novels]}


# ── AI Assistant ──
@app.get("/api/ai/chapter-summary")
def get_chapter_summary(novel_slug: str, chapter_number: int):
    summary = db.get_chapter_summary(novel_slug, chapter_number)
    if summary:
        return {"summary": summary}
    raise HTTPException(status_code=404, detail="Summary not found")


@app.get("/api/ai/character-recap")
def get_character_recap(novel_slug: str, character_name: str):
    recap = db.get_character_recap(novel_slug, character_name)
    return {"recap": recap}


# ── Analytics ──
@app.get("/api/analytics/reads")
def get_reads_analytics(days: int = 7):
    daily = db.get_daily_reads(days)
    return {"daily": daily}


class TrackViewRequest(BaseModel):
    novel_slug: Optional[str] = None
    chapter_number: Optional[int] = None
    page: str

@app.post("/api/analytics/view")
def track_view(req: TrackViewRequest, x_reader_id: Optional[str] = Header(None)):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    # In production, store this in analytics DB
    return {"ok": True, "tracked": True}


# ── Rankings ──
@app.get("/api/rankings")
def get_rankings(limit: int = 20):
    novels = db.get_rankings(limit)
    return {"novels": novels}


# ── Reader History ──
@app.get("/api/reader/history")
def get_reader_history(x_reader_id: Optional[str] = Header(None), limit: int = 100):
    reader_id = get_reader_id(x_reader_id)
    reader = db.get_or_create_reader(reader_id)
    history = db.get_reader_history(str(reader["id"]), limit)
    return {"history": history}


# ── Novels by slugs ──
from typing import List

class SlugsRequest(BaseModel):
    slugs: List[str]

@app.post("/api/novels/by-slugs")
def get_novels_by_slugs(req: SlugsRequest):
    novels = db.get_novels_by_slugs(req.slugs)
    return {"novels": novels}


# ── Novels export (for Astro) ──
@app.get("/api/novels")
def get_all_novels():
    novels = db.get_all_novels()
    result = []
    for n in novels:
        chapters = db.get_all_chapters(n.slug)
        characters = db.get_characters(n.slug)
        result.append({
            "slug": n.slug,
            "title": n.title,
            "genre": n.genre,
            "total_chapters_planned": n.total_chapters_planned,
            "chapters_written": len(chapters),
            "status": n.status,
            "chapters": [
                {
                    "chapter_number": c.chapter_number,
                    "title": c.title,
                    "word_count": c.word_count,
                    "content": c.content,
                }
                for c in chapters
            ],
            "characters": [
                {
                    "name": ch.name,
                    "role": ch.role,
                    "description": ch.description,
                }
                for ch in characters
            ],
        })
    return {"novels": result}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
