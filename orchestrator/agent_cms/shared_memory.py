#!/usr/bin/env python3
"""
Shared Memory - Redis-based key-value store for agent coordination.
Agents read/write shared state, context, decisions, and temporary data here.
"""
import json
import logging
import sqlite3
import time
from datetime import datetime, timedelta
from typing import Any, Optional, List

import redis

from config import REDIS_HOST, REDIS_PORT, BASE_DIR

logger = logging.getLogger("agent_cms.memory")

# Redis key namespaces
NAMESPACES = {
    "context": "cms:ctx",        # Shared context between agents
    "state": "cms:state",        # Pipeline state
    "decision": "cms:dec",       # Agent decisions
    "quota": "cms:quota",        # API quota tracking
    "lock": "cms:lock",          # Distributed locks
    "queue": "cms:q",            # Task queues
    "metrics": "cms:metric",     # Performance metrics
}


class _SQLiteFallback:
    """Persistent SQLite fallback for shared memory when Redis is down."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or str(BASE_DIR / "data" / "shared_memory_fallback.db")
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS kv_store (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    expires_at REAL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_kv_expires ON kv_store(expires_at)
            """)
            conn.commit()

    def _clean_expired(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM kv_store WHERE expires_at IS NOT NULL AND expires_at < ?", (time.time(),))
                conn.commit()
        except Exception as e:
            logger.warning(f"[SQLITE_FALLBACK] Clean expired error: {e}")

    def get(self, key: str) -> Optional[str]:
        self._clean_expired()
        try:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    "SELECT value FROM kv_store WHERE key = ? AND (expires_at IS NULL OR expires_at >= ?)",
                    (key, time.time()),
                ).fetchone()
                return row[0] if row else None
        except Exception as e:
            logger.warning(f"[SQLITE_FALLBACK] Get error: {e}")
            return None

    def set(self, key: str, value: str, ttl: Optional[int] = None):
        try:
            expires_at = time.time() + ttl if ttl else None
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO kv_store (key, value, expires_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, expires_at=excluded.expires_at",
                    (key, value, expires_at),
                )
                conn.commit()
        except Exception as e:
            logger.warning(f"[SQLITE_FALLBACK] Set error: {e}")

    def delete(self, key: str):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM kv_store WHERE key = ?", (key,))
                conn.commit()
        except Exception as e:
            logger.warning(f"[SQLITE_FALLBACK] Delete error: {e}")

    def keys(self, prefix: str) -> List[str]:
        self._clean_expired()
        try:
            with sqlite3.connect(self.db_path) as conn:
                rows = conn.execute(
                    "SELECT key FROM kv_store WHERE key LIKE ? AND (expires_at IS NULL OR expires_at >= ?)",
                    (prefix + "%", time.time()),
                ).fetchall()
                return [r[0] for r in rows]
        except Exception as e:
            logger.warning(f"[SQLITE_FALLBACK] Keys error: {e}")
            return []

    def lpush(self, key: str, value: str) -> int:
        # For queue fallback: store as JSON array
        current = self.get(key)
        arr = json.loads(current) if current else []
        arr.append(value)
        self.set(key, json.dumps(arr))
        return len(arr)

    def rpop(self, key: str) -> Optional[str]:
        current = self.get(key)
        if not current:
            return None
        arr = json.loads(current)
        if not arr:
            return None
        val = arr.pop(0)
        self.set(key, json.dumps(arr))
        return val

    def llen(self, key: str) -> int:
        current = self.get(key)
        if not current:
            return 0
        arr = json.loads(current)
        return len(arr)


class SharedMemory:
    """Redis-backed shared memory for multi-agent coordination."""

    def __init__(self, host: str = None, port: int = None, db: int = 0):
        self.r = redis.Redis(
            host=host or REDIS_HOST,
            port=port or REDIS_PORT,
            db=db,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        try:
            self.r.ping()
            logger.info("[SHARED_MEMORY] Connected to Redis")
        except redis.ConnectionError:
            logger.warning("[SHARED_MEMORY] Redis unavailable, using SQLite fallback")
            self.r = None
            self._fallback = _SQLiteFallback()

    # --- Core KV Operations ---
    def set(self, namespace: str, key: str, value: Any, ttl: int = None):
        """Store value in shared memory with optional TTL (seconds)."""
        full_key = f"{NAMESPACES[namespace]}:{key}"
        serialized = json.dumps({"v": value, "ts": datetime.now().isoformat()})
        if self.r:
            self.r.set(full_key, serialized, ex=ttl)
        else:
            self._fallback.set(full_key, serialized, ttl=ttl)

    def get(self, namespace: str, key: str, default: Any = None) -> Any:
        """Retrieve value from shared memory."""
        full_key = f"{NAMESPACES[namespace]}:{key}"
        try:
            if self.r:
                raw = self.r.get(full_key)
            else:
                raw = self._fallback.get(full_key)
            if raw:
                if isinstance(raw, bytes):
                    raw = raw.decode()
                return json.loads(raw)["v"]
        except Exception as e:
            logger.warning(f"[SHARED_MEMORY] Get error: {e}")
        return default

    def delete(self, namespace: str, key: str):
        full_key = f"{NAMESPACES[namespace]}:{key}"
        if self.r:
            self.r.delete(full_key)
        else:
            self._fallback.delete(full_key)

    def keys(self, namespace: str, pattern: str = "*") -> List[str]:
        """List keys in namespace."""
        prefix = f"{NAMESPACES[namespace]}:{pattern}"
        if self.r:
            return [k.replace(f"{NAMESPACES[namespace]}:", "") for k in self.r.keys(prefix)]
        return [k.replace(f"{NAMESPACES[namespace]}:", "") for k in self._fallback.keys(prefix.rstrip("*"))]

    # --- Context Management ---
    def set_context(self, agent_name: str, context: dict, ttl: int = 3600):
        """Agent publishes its current context for others to read."""
        self.set("context", agent_name, context, ttl=ttl)

    def get_context(self, agent_name: str) -> dict:
        """Read another agent's context."""
        return self.get("context", agent_name, default={})

    def get_all_contexts(self) -> dict:
        """Get all agents' contexts."""
        result = {}
        for key in self.keys("context"):
            result[key] = self.get("context", key, {})
        return result

    # --- Pipeline State ---
    def set_pipeline_state(self, pipeline_name: str, state: dict):
        """Update pipeline state."""
        self.set("state", pipeline_name, state, ttl=86400)

    def get_pipeline_state(self, pipeline_name: str) -> dict:
        return self.get("state", pipeline_name, default={
            "status": "idle",
            "last_run": None,
            "last_success": None,
            "error_count": 0,
            "content_produced": 0,
        })

    # --- Quota Tracking ---
    def record_api_call(self, provider: str, tokens_used: int = 0):
        """Track API usage for quota management."""
        today = datetime.now().strftime("%Y-%m-%d")
        key = f"{provider}:{today}"

        current = self.get("quota", key, default={"calls": 0, "tokens": 0})
        current["calls"] += 1
        current["tokens"] += tokens_used
        current["last_call"] = datetime.now().isoformat()
        self.set("quota", key, current, ttl=432000)  # 5 days

    def get_quota_status(self, provider: str) -> dict:
        """Get today's usage for a provider."""
        today = datetime.now().strftime("%Y-%m-%d")
        return self.get("quota", f"{provider}:{today}", default={"calls": 0, "tokens": 0})

    # --- Distributed Locks ---
    def acquire_lock(self, lock_name: str, agent_name: str, ttl: int = 300) -> bool:
        """Try to acquire a distributed lock. Returns True if successful."""
        full_key = f"{NAMESPACES['lock']}:{lock_name}"
        if self.r:
            # NX = only set if not exists
            acquired = self.r.set(full_key, agent_name, nx=True, ex=ttl)
            if acquired:
                logger.info(f"[LOCK] {agent_name} acquired '{lock_name}'")
                return True
            else:
                owner = self.r.get(full_key)
                logger.warning(f"[LOCK] {agent_name} failed to acquire '{lock_name}' (held by {owner})")
                return False
        else:
            # SQLite fallback: check if lock exists and not expired
            existing = self._fallback.get(full_key)
            if not existing:
                self._fallback.set(full_key, agent_name, ttl=ttl)
                return True
            return False

    def release_lock(self, lock_name: str, agent_name: str) -> bool:
        """Release a lock (only if owned by this agent)."""
        full_key = f"{NAMESPACES['lock']}:{lock_name}"
        if self.r:
            owner = self.r.get(full_key)
            if owner == agent_name:
                self.r.delete(full_key)
                logger.info(f"[LOCK] {agent_name} released '{lock_name}'")
                return True
            logger.warning(f"[LOCK] {agent_name} cannot release '{lock_name}' (owned by {owner})")
            return False
        else:
            existing = self._fallback.get(full_key)
            if existing == agent_name:
                self._fallback.delete(full_key)
                return True
            return False

    def is_locked(self, lock_name: str) -> bool:
        full_key = f"{NAMESPACES['lock']}:{lock_name}"
        if self.r:
            return self.r.exists(full_key) > 0
        return self._fallback.get(full_key) is not None

    # --- Task Queue ---
    def enqueue(self, queue_name: str, task: dict) -> int:
        """Add task to queue. Returns queue length."""
        full_key = f"{NAMESPACES['queue']}:{queue_name}"
        serialized = json.dumps(task)
        if self.r:
            return self.r.lpush(full_key, serialized)
        else:
            return self._fallback.lpush(full_key, serialized)

    def dequeue(self, queue_name: str) -> Optional[dict]:
        """Pop task from queue (FIFO)."""
        full_key = f"{NAMESPACES['queue']}:{queue_name}"
        try:
            if self.r:
                raw = self.r.rpop(full_key)
            else:
                raw = self._fallback.rpop(full_key)
            if raw:
                return json.loads(raw)
        except Exception as e:
            logger.warning(f"[QUEUE] Dequeue error: {e}")
        return None

    def queue_length(self, queue_name: str) -> int:
        full_key = f"{NAMESPACES['queue']}:{queue_name}"
        if self.r:
            return self.r.llen(full_key) or 0
        return self._fallback.llen(full_key)

    # --- Metrics ---
    def record_metric(self, metric_name: str, value: float, labels: dict = None):
        """Record a performance metric."""
        entry = {
            "value": value,
            "labels": labels or {},
            "timestamp": datetime.now().isoformat()
        }
        key = f"{metric_name}:{datetime.now().strftime('%H')}"
        # Store as list, append
        current = self.get("metrics", key, default=[])
        current.append(entry)
        # Keep only last 100 entries
        current = current[-100:]
        self.set("metrics", key, current, ttl=86400)

    def get_metrics(self, metric_name: str, hours: int = 24) -> List[dict]:
        """Get metrics for last N hours."""
        results = []
        now = datetime.now()
        for i in range(hours):
            hour_key = (now - timedelta(hours=i)).strftime("%H")
            key = f"{metric_name}:{hour_key}"
            data = self.get("metrics", key, default=[])
            results.extend(data)
        return sorted(results, key=lambda x: x["timestamp"])
