#!/usr/bin/env python3
"""
Embedding service — Cloudflare AI only.
Primary: Cloudflare AI @cf/baai/bge-base-en-v1.5 (fast, free, multilingual OK)
"""
import os
import requests
from typing import List
from pathlib import Path
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

def _load_env(key: str, default: str = "") -> str:
    if os.getenv(key):
        return os.getenv(key)
    env_path = BASE_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if line.startswith(f"{key}="):
                return line.split("=", 1)[1].strip().strip('"')
    return default

# Cloudflare
CF_BASE_URL = _load_env("LLM_CF_BASE_URL", "")
CF_API_KEY = _load_env("LLM_CF_API_KEY", "")
CF_EMBED_MODEL = "@cf/baai/bge-base-en-v1.5"


class EmbeddingService:
    """Generate embeddings with Cloudflare AI."""

    def __init__(self):
        self.vector_size = 768  # Cloudflare bge-base

    def _cloudflare_embed(self, text: str) -> List[float]:
        url = f"{CF_BASE_URL}/{CF_EMBED_MODEL}"
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {CF_API_KEY}", "Content-Type": "application/json"},
            json={"text": [text[:512]]},  # Cloudflare limit
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json().get("result", {}).get("data", [[]])
        return data[0] if data else []

    def embed(self, text: str) -> List[float]:
        try:
            return self._cloudflare_embed(text)
        except Exception as e:
            print(f"[EMBED] Cloudflare failed ({e})")
            return []

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        results = []
        for t in texts:
            results.append(self.embed(t))
        return results
