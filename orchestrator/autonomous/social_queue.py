#!/usr/bin/env python3
"""
Auto Social Media Queue — Generate social posts from blog/novel content.
Creates: Facebook, Zalo, Twitter/X posts with captions, quotes, hashtags.
"""
import json
import re
from pathlib import Path
from datetime import datetime

from llm_client import MultiLLMClient
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

QUEUE_DIR = CONTENT_DIR / "social_queue"
QUEUE_DIR.mkdir(parents=True, exist_ok=True)


class SocialQueueAgent:
    """Generates social media posts from content."""

    def __init__(self):
        self.llm = MultiLLMClient()

    def from_blog(self, article: dict) -> dict:
        """Generate social posts from a blog article."""
        prompt = f"""Tạo 3 bài đăng mạng xã hội từ bài viết sau:

Tiêu đề: {article['title']}
Nội dung: {article['content'][:1500]}...

Yêu cầu mỗi bài:
1. Caption ngắn gọn, hấp dẫn (tối đa 200 chữ)
2. Một câu quote nổi bật từ bài viết
3. 3-5 hashtag phù hợp
4. CTA nhẹ (đọc tiếp, bình luận, chia sẻ)

Trả về JSON array với keys: platform (facebook/zalo/twitter), caption, quote, hashtags (list), cta.
"""
        result = self.llm.generate(prompt, temperature=0.8, max_tokens=1500)
        # Try parse JSON
        try:
            match = re.search(r'\[.*\]', result, re.DOTALL)
            if match:
                posts = json.loads(match.group(0))
            else:
                posts = self._fallback_posts(article)
        except Exception:
            posts = self._fallback_posts(article)

        queue_item = {
            "source": article.get("slug", "unknown"),
            "source_type": "blog",
            "created_at": datetime.now().isoformat(),
            "posts": posts,
            "status": "pending",
        }
        self._save(queue_item)
        return queue_item

    def from_novel_chapter(self, chapter: dict, novel_title: str = "") -> dict:
        """Generate social posts from a novel chapter."""
        prompt = f"""Tạo 2 bài đăng mạng xã hội từ chương truyện sau:

Truyện: {novel_title}
Chương: {chapter['title']}
Nội dung: {chapter['content'][:1200]}...

Yêu cầu:
1. Caption gây tò mò, không spoil quá nhiều
2. Quote 1 câu hay từ chương
3. Hashtag #truyện #tiểuthuyết #mạtthế #votậnmạtthế
4. Link đọc truyện (giả định)

Trả về JSON array với keys: platform, caption, quote, hashtags, cta.
"""
        result = self.llm.generate(prompt, temperature=0.9, max_tokens=1200)
        try:
            match = re.search(r'\[.*\]', result, re.DOTALL)
            if match:
                posts = json.loads(match.group(0))
            else:
                posts = self._fallback_posts_novel(chapter, novel_title)
        except Exception:
            posts = self._fallback_posts_novel(chapter, novel_title)

        queue_item = {
            "source": f"novel_{chapter['chapter_number']}",
            "source_type": "novel",
            "created_at": datetime.now().isoformat(),
            "posts": posts,
            "status": "pending",
        }
        self._save(queue_item)
        return queue_item

    def _fallback_posts(self, article: dict) -> list:
        title = article['title']
        return [
            {
                "platform": "facebook",
                "caption": f"Mới đăng: {title}. Đọc ngay và chia sẻ suy nghĩ của bạn!",
                "quote": title,
                "hashtags": ["#blog", "#tuzy", "#newpost"],
                "cta": "Đọc tiếp →",
            }
        ]

    def _fallback_posts_novel(self, chapter: dict, novel_title: str) -> list:
        return [
            {
                "platform": "facebook",
                "caption": f"Chương mới {novel_title}: {chapter['title']} vừa ra mắt! 🔥",
                "quote": chapter['title'],
                "hashtags": ["#truyện", "#tiểuthuyết", "#mạtthế", "#votậnmạtthế"],
                "cta": "Đọc ngay →",
            }
        ]

    def _save(self, item: dict):
        filename = f"{item['source']}_{datetime.now().strftime('%H%M%S')}.json"
        with open(QUEUE_DIR / filename, "w", encoding="utf-8") as f:
            json.dump(item, f, ensure_ascii=False, indent=2)

    def list_pending(self) -> list:
        pending = []
        for f in sorted(QUEUE_DIR.glob("*.json")):
            with open(f) as fp:
                item = json.load(fp)
            if item.get("status") == "pending":
                item["_file"] = str(f)
                pending.append(item)
        return pending


if __name__ == "__main__":
    agent = SocialQueueAgent()
    # Test with a dummy article
    test = {"title": "Test bài viết", "slug": "test", "content": "Nội dung test..."}
    result = agent.from_blog(test)
    print(json.dumps(result, ensure_ascii=False, indent=2))