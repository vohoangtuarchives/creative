#!/usr/bin/env python3
"""
#10 Memory Layers - 3-tier memory: short-term (Redis), long-term (SQLite), eternal (files+embeddings).
"""
import json
import hashlib
from datetime import datetime, timedelta
from config import REDIS_HOST, REDIS_PORT


class ShortTermMemory:
    """Session-level context, TTL 1 hour."""

    def __init__(self):
        try:
            import redis as redis_lib
            self.r = redis_lib.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
            self.r.ping()
        except Exception:
            self.r = None
            self._local = {}

    def _key(self, agent: str, context: str) -> str:
        return f"stm:{agent}:{context}"

    def remember(self, agent: str, context: str, data: dict, ttl: int = 3600):
        k = self._key(agent, context)
        v = json.dumps({"data": data, "ts": datetime.now().isoformat()})
        if self.r:
            self.r.setex(k, ttl, v)
        else:
            self._local[k] = v

    def recall(self, agent: str, context: str) -> dict:
        k = self._key(agent, context)
        try:
            if self.r:
                v = self.r.get(k)
            else:
                v = self._local.get(k)
            return json.loads(v)["data"] if v else {}
        except Exception:
            return {}


class EternalMemory:
    """World lore, character bibles - stored as files with embedding index."""

    def __init__(self, base_dir: str = None):
        if base_dir is None:
            from config import BASE_DIR
            base_dir = str(BASE_DIR / "eternal")
        from pathlib import Path
        self.dir = Path(base_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.index_file = self.dir / "embeddings_index.json"
        self.index = json.loads(self.index_file.read_text()) if self.index_file.exists() else {}

    def store(self, category: str, name: str, content: str, embedding: list = None):
        """Store eternal knowledge with optional embedding."""
        cat_dir = self.dir / category
        cat_dir.mkdir(exist_ok=True)
        filepath = cat_dir / f"{name}.txt"
        filepath.write_text(content, encoding="utf-8")

        # Simple hash-based index if no embedding provided
        idx_key = f"{category}:{name}"
        self.index[idx_key] = {
            "file": str(filepath),
            "hash": hashlib.md5(content.encode()).hexdigest()[:16],
            "embedding": embedding,
            "updated": datetime.now().isoformat(),
        }
        self.index_file.write_text(json.dumps(self.index, ensure_ascii=False, indent=2))

    def retrieve(self, category: str, name: str) -> str:
        filepath = self.dir / category / f"{name}.txt"
        return filepath.read_text(encoding="utf-8") if filepath.exists() else ""

    def search_by_embedding(self, query_embedding: list, top_k: int = 3) -> list:
        """Find most similar entries by cosine similarity."""
        import math
        def cosine(a, b):
            dot = sum(x * y for x, y in zip(a, b))
            norm_a = math.sqrt(sum(x * x for x in a))
            norm_b = math.sqrt(sum(x * x for x in b))
            return dot / (norm_a * norm_b + 1e-9)

        results = []
        for key, meta in self.index.items():
            emb = meta.get("embedding")
            if emb:
                sim = cosine(query_embedding, emb)
                results.append((key, sim, meta["file"]))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]


class MemoryLayerManager:
    """Unified interface for all 3 memory tiers."""

    def __init__(self):
        self.short = ShortTermMemory()
        self.eternal = EternalMemory()
        # Long-term is ContentRegistry (already exists in agent_cms)
        from agent_cms import ContentRegistry
        self.long = ContentRegistry()

    def save_context(self, agent: str, context_type: str, data: dict, tier: str = "short"):
        if tier == "short":
            self.short.remember(agent, context_type, data)
        elif tier == "eternal":
            self.eternal.store(context_type, agent, json.dumps(data, ensure_ascii=False))
        else:
            # long-term handled by ContentRegistry directly
            pass

    def get_context(self, agent: str, context_type: str, tier: str = "short") -> dict:
        if tier == "short":
            return self.short.recall(agent, context_type)
        elif tier == "eternal":
            raw = self.eternal.retrieve(context_type, agent)
            try:
                return json.loads(raw)
            except Exception:
                return {"content": raw}
        return {}
