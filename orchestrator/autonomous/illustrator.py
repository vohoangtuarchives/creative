#!/usr/bin/env python3
"""
Auto Illustration — Generate images using Cloudflare AI (free).
Supports: text-to-image (SDXL, Dreamshaper), blog thumbnails, novel covers.
"""
import os
import re
import requests
from pathlib import Path
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

MEDIA_DIR = MEDIA_DIR
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# Cloudflare Workers AI config
_CF_ACCOUNT_ID = os.getenv("LLM_CF_ACCOUNT_ID", "856b9232d795368a91103c9538ca6993")
_CF_API_KEY = os.getenv("LLM_CF_API_KEY", "")
_CF_BASE_URL = f"https://api.cloudflare.com/client/v4/accounts/{_CF_ACCOUNT_ID}/ai/run"

# Models
MODEL_DREAMSHAPER = "@cf/lykon/dreamshaper-8-lcm"
MODEL_SDXL = "@cf/stabilityai/stable-diffusion-xl-base-1.0"


class IllustratorAgent:
    """Generates AI images using Cloudflare Workers AI."""

    def __init__(self, model: str = MODEL_SDXL):
        self.model = model
        self.headers = {
            "Authorization": f"Bearer {_CF_API_KEY}",
            "Content-Type": "application/json",
        }

    def generate_image(self, prompt: str, output_path: Path, width: int = 1024, height: int = 1024) -> bool:
        """Generate image from text prompt. Returns True on success."""
        endpoint = f"{_CF_BASE_URL}/{self.model}"
        payload = {"prompt": prompt}

        try:
            resp = requests.post(endpoint, headers=self.headers, json=payload, timeout=60)
            resp.raise_for_status()

            if not resp.headers.get("content-type", "").startswith("image"):
                print(f"[ILLUSTRATOR] Unexpected response: {resp.text[:200]}")
                return False

            with open(output_path, "wb") as f:
                f.write(resp.content)
            print(f"[ILLUSTRATOR] Saved: {output_path} ({len(resp.content)} bytes)")
            return True
        except Exception as e:
            print(f"[ILLUSTRATOR] Failed: {e}")
            return False

    def generate_blog_thumbnail(self, article: dict) -> Path:
        """Generate a blog thumbnail from article title."""
        slug = article.get("slug", "thumb")
        title = article.get("title", "")
        lang = article.get("language", "vi")

        # Build prompt from title
        prompt = self._build_blog_prompt(title, lang)
        output_path = MEDIA_DIR / f"{slug}.png"

        # Try SDXL first (1024x1024)
        if self.generate_image(prompt, output_path):
            return output_path

        # Fallback to Dreamshaper (faster, 512x512)
        self.model = MODEL_DREAMSHAPER
        if self.generate_image(prompt, output_path):
            return output_path

        return None

    def generate_novel_cover(self, chapter_title: str, chapter_content: str, novel_title: str = "") -> Path:
        """Generate a novel chapter cover."""
        prompt = self._build_novel_prompt(novel_title, chapter_title, chapter_content)
        filename = f"{self._slugify(chapter_title)}.png"
        output_path = MEDIA_DIR / "illustrations" / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if self.generate_image(prompt, output_path):
            return output_path
        return None

    def _build_blog_prompt(self, title: str, lang: str = "vi") -> str:
        """Create an English image prompt from blog title."""
        import random
        # Simple keyword extraction
        keywords = title.lower()
        # Remove common Vietnamese stop words
        for sw in ["củ", "các", "những", "và", "cho", "vớ", "trong", "để", "là", "một"]:
            keywords = keywords.replace(f" {sw} ", " ")

        # High-quality anime/nature styles for blog thumbnails
        styles = [
            "masterpiece, best quality, ultra detailed, anime style, vibrant nature landscape, bright and cheerful, scenic view, studio ghibli inspired, sharp focus, vivid colors",
            "masterpiece, best quality, ultra detailed, beautiful landscape painting, lush green mountains, clear blue sky, serene lake, warm sunlight, sharp focus, rich colors",
            "masterpiece, best quality, ultra detailed, anime scenery, peaceful countryside, cherry blossom trees, soft pastel colors, dreamy atmosphere, sharp focus",
            "masterpiece, best quality, ultra detailed, stunning nature landscape, golden hour, rolling hills, wildflowers, cinematic lighting, sharp focus, vivid colors",
            "masterpiece, best quality, ultra detailed, fantasy anime landscape, floating islands, crystal clear water, magical glow, vivid colors, sharp focus",
            "masterpiece, best quality, ultra detailed, cozy anime village, morning mist, green meadows, colorful wildflowers, warm sunrise, sharp focus",
            "masterpiece, best quality, ultra detailed, epic mountain landscape, dramatic clouds, pine forest, peaceful valley, breathtaking view, sharp focus",
            "masterpiece, best quality, ultra detailed, watercolor painting style, serene river, autumn forest, soft light, artistic, sharp focus, rich texture",
        ]
        style = random.choice(styles)

        prompt = f"{style}, {keywords}, no text, no words, no letters, no typography, no watermark"
        return prompt[:500]

    def _build_novel_prompt(self, novel: str, chapter: str, scene: str) -> str:
        """Create an English image prompt for novel chapter."""
        genre = "dark fantasy, dramatic lighting"
        if "mạt thế" in novel.lower() or "zombie" in novel.lower():
            genre = "post-apocalyptic zombie survival, dark atmosphere, cinematic"
        elif " võ" in novel.lower():
            genre = "martial arts fantasy, ancient China, epic battle"

        prompt = f"{genre}, {chapter}, digital art, highly detailed, 4k, dramatic scene"
        return prompt[:500]

    def _slugify(self, text: str) -> str:
        return re.sub(r"[^\w]", "_", text.lower())[:50]


if __name__ == "__main__":
    agent = IllustratorAgent()
    # Test blog thumbnail
    test_article = {
        "slug": "test-thumbnail",
        "title": "Lối sống tối giản cho ngườ bận rộn",
        "language": "vi",
    }
    fp = agent.generate_blog_thumbnail(test_article)
    print(f"Thumbnail: {fp}")
