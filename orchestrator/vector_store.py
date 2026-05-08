#!/usr/bin/env python3
"""
Vector Store — Qdrant wrapper for novel RAG.
Collections:
  - novel_chapters: chapter content + metadata
  - story_bible: character profiles, world rules, plot points
"""
import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from typing import List, Dict, Optional
from embedding import EmbeddingService

QDRANT_HOST = "localhost"
QDRANT_PORT = 6333
VECTOR_SIZE = 768  # BGE-M3 default


class NovelVectorStore:
    """RAG layer for long-form fiction."""

    def __init__(self):
        self.client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
        self.embedder = EmbeddingService()
        self._ensure_collections()

    def _ensure_collections(self):
        """Create collections if they don't exist."""
        for name in ["novel_chapters", "story_bible"]:
            if not self.client.collection_exists(name):
                self.client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
                )
                print(f"[VectorStore] Created collection: {name}")

    # ── Chapters ──

    def index_chapter(self, novel_slug: str, chapter_num: int, title: str, content: str, characters: List[str]):
        """Index a chapter into Qdrant."""
        text = f"Chương {chapter_num}: {title}\n\n{content[:4000]}"
        vector = self.embedder.embed(text)
        if not vector:
            return False

        self.client.upsert(
            collection_name="novel_chapters",
            points=[
                PointStruct(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"{novel_slug}_ch{chapter_num:03d}"),
                    vector=vector,
                    payload={
                        "novel_slug": novel_slug,
                        "chapter_number": chapter_num,
                        "title": title,
                        "characters": characters,
                        "content_preview": content[:500],
                    },
                )
            ],
        )
        return True

    def retrieve_chapters(self, novel_slug: str, query: str, top_k: int = 3) -> List[Dict]:
        """Retrieve top-K chapters semantically related to query."""
        vector = self.embedder.embed(query)
        if not vector:
            return []

        from qdrant_client.models import Filter, FieldCondition, MatchValue
        results = self.client.query_points(
            collection_name="novel_chapters",
            query=vector,
            limit=top_k,
            query_filter=Filter(
                must=[FieldCondition(key="novel_slug", match=MatchValue(value=novel_slug))]
            ),
        )
        return [
            {
                "chapter_number": p.payload["chapter_number"],
                "title": p.payload["title"],
                "characters": p.payload.get("characters", []),
                "preview": p.payload.get("content_preview", ""),
                "score": p.score,
            }
            for p in results.points
        ]

    # ── Bible entries ──

    def index_bible_entry(self, novel_slug: str, entry_type: str, name: str, content: str):
        """Index a story bible entry (character, world_rule, plot_point, etc)."""
        text = f"[{entry_type}] {name}\n{content}"
        vector = self.embedder.embed(text)
        if not vector:
            return False

        self.client.upsert(
            collection_name="story_bible",
            points=[
                PointStruct(
                    id=uuid.uuid5(uuid.NAMESPACE_DNS, f"{novel_slug}_{entry_type}_{name}"),
                    vector=vector,
                    payload={
                        "novel_slug": novel_slug,
                        "entry_type": entry_type,
                        "name": name,
                        "content": content,
                    },
                )
            ],
        )
        return True

    def retrieve_bible(self, novel_slug: str, query: str, top_k: int = 3) -> List[Dict]:
        """Retrieve top-K bible entries related to query."""
        vector = self.embedder.embed(query)
        if not vector:
            return []

        from qdrant_client.models import Filter, FieldCondition, MatchValue
        results = self.client.query_points(
            collection_name="story_bible",
            query=vector,
            limit=top_k,
            query_filter=Filter(
                must=[FieldCondition(key="novel_slug", match=MatchValue(value=novel_slug))]
            ),
        )
        return [
            {
                "entry_type": p.payload["entry_type"],
                "name": p.payload["name"],
                "content": p.payload["content"],
                "score": p.score,
            }
            for p in results.points
        ]

    # ── Utilities ──

    def delete_novel(self, novel_slug: str):
        """Remove all data for a novel."""
        for collection in ["novel_chapters", "story_bible"]:
            self.client.delete(
                collection_name=collection,
                points_selector={
                    "filter": {
                        "must": [{"key": "novel_slug", "match": {"value": novel_slug}}]
                    }
                },
            )
