import os
from pathlib import Path

# Determine project root: use env var or auto-detect from this file's location.
_BASE_DIR_OVERRIDE = os.getenv("CREATIVE_HOUSE_DIR", "")
if _BASE_DIR_OVERRIDE:
    BASE_DIR = Path(_BASE_DIR_OVERRIDE).resolve()
else:
    # This file lives in <repo>/orchestrator/config.py
    BASE_DIR = Path(__file__).resolve().parent.parent

CONTENT_DIR = BASE_DIR / "content"
MEDIA_DIR = BASE_DIR / "media"
WEBSITE_DIR = BASE_DIR / "website"
OUTPUT_DIR = WEBSITE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"
DATA_DIR = BASE_DIR / "data"

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "chat")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.kimi.com/coding/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "kimi-for-coding")
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

SITE_NAME = os.getenv("SITE_NAME", "Creative House")
SITE_TAGLINE = os.getenv("SITE_TAGLINE", "Nơi ý tưởng được sinh ra tự động")
SITE_URL = os.getenv("SITE_URL", "")
SITE_LANGUAGE = os.getenv("SITE_LANGUAGE", "vi")

for d in [CONTENT_DIR, MEDIA_DIR, OUTPUT_DIR, LOGS_DIR, DATA_DIR]:
    d.mkdir(parents=True, exist_ok=True)
