import json
import os
import requests
from typing import Optional

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://localhost:5678/webhook/creative-house")
FACEBOOK_ENABLED = os.getenv("FACEBOOK_ENABLED", "false").lower() == "true"


def notify_publish(article: dict, social_content: Optional[dict] = None):
    """Send webhook to n8n when new article is published."""
    if not FACEBOOK_ENABLED:
        return

    url = f"https://tuzy.vn/{article['slug']}.html"
    thumbnail = article.get("thumbnail", "")
    # Build absolute thumbnail URL if relative path
    if thumbnail and not thumbnail.startswith("http"):
        thumbnail = f"https://tuzy.vn/{thumbnail.lstrip('/')}"

    payload = {
        "title": article.get("title"),
        "excerpt": article.get("excerpt", ""),
        "url": url,
        "thumbnail_url": thumbnail,
        "slug": article.get("slug"),
        "tags": article.get("tags", []),
        "word_count": article.get("word_count"),
        "read_time": article.get("read_time"),
    }

    try:
        resp = requests.post(
            N8N_WEBHOOK_URL,
            json=payload,
            timeout=30,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
    except Exception as e:
        print(f"[Webhook] Failed to notify: {e}")
