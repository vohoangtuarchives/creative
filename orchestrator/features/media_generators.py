#!/usr/bin/env python3
"""
#3 Podcast, #4 Visual Novel, #25 YouTube Shorts - Media generation features.
"""
import subprocess
from pathlib import Path
from datetime import datetime
import requests
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR


class PodcastGenerator:
    """#3 Generate audio from text using edge-tts."""

    def __init__(self, voice: str = "vi-VN-HoaiMyNeural"):
        self.voice = voice
        self.output_dir = MEDIA_DIR / 'audio'
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self, title: str, text: str) -> Path:
        """Generate MP3 from text."""
        safe_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filepath = self.output_dir / f"{safe_title}.mp3"

        try:
            import edge_tts
            import asyncio

            async def _gen():
                communicate = edge_tts.Communicate(text[:5000], self.voice)
                await communicate.save(str(filepath))

            asyncio.run(_gen())
            return filepath
        except ImportError:
            # Fallback: create placeholder
            filepath.write_text("# Podcast placeholder - install edge-tts: pip install edge-tts")
            return filepath
        except Exception as e:
            print(f"[Podcast] Error: {e}")
            return None


class VisualNovelGenerator:
    """#4 Generate AI illustrations for novel chapters."""

    def __init__(self, provider: str = "pollinations"):
        self.provider = provider
        self.output_dir = MEDIA_DIR / 'visuals'
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_scene(self, prompt: str, chapter_num: int, scene_num: int) -> Path:
        """Generate illustration for a scene."""
        filename = f"scene_ch{chapter_num:03d}_{scene_num:02d}.png"
        filepath = self.output_dir / filename

        if self.provider == "pollinations":
            url = f"https://image.pollinations.ai/prompt/{requests.utils.quote(prompt)}?width=1024&height=1024&nologo=true"
            try:
                resp = requests.get(url, timeout=60)
                if resp.status_code == 200:
                    filepath.write_bytes(resp.content)
                    return filepath
            except Exception as e:
                print(f"[Visual] Error: {e}")

        return None

    def generate_for_chapter(self, chapter: dict, chapter_num: int, count: int = 3) -> list[Path]:
        """Generate multiple illustrations for a chapter."""
        # Extract key scenes from chapter content
        content = chapter.get("content", "")
        paragraphs = [p for p in content.split("\n\n") if len(p) > 100][:count]

        images = []
        for i, para in enumerate(paragraphs):
            prompt = f"Novel illustration, dramatic scene: {para[:200]}"
            img = self.generate_scene(prompt, chapter_num, i + 1)
            if img:
                images.append(img)
        return images


class YouTubeShortsGenerator:
    """#25 Generate vertical video from dramatic quotes."""

    def __init__(self):
        self.output_dir = MEDIA_DIR / 'shorts'
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def extract_quotes(self, text: str, count: int = 3) -> list[str]:
        """Extract dramatic quotes from text."""
        lines = [l.strip() for l in text.split("\n") if len(l.strip()) > 30 and len(l.strip()) < 150]
        # Sort by intensity (presence of !, ?, dramatic words)
        scored = []
        for line in lines:
            score = line.count("!") + line.count("?") + line.count("—")
            scored.append((score, line))
        scored.sort(reverse=True)
        return [q for _, q in scored[:count]]

    def generate_short(self, title: str, quote: str, output_name: str) -> Path:
        """Generate vertical video with text overlay."""
        filepath = self.output_dir / f"{output_name}.mp4"

        # Use ffmpeg to create video
        # Requires ffmpeg and a background image or color
        try:
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=5",
                "-vf", f"drawtext=text='{quote[:100]}':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=(h-text_h)/2:fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "-c:v", "libx264", "-t", "5", "-pix_fmt", "yuv420p",
                str(filepath)
            ]
            subprocess.run(cmd, capture_output=True, timeout=30)
            return filepath if filepath.exists() else None
        except Exception as e:
            print(f"[Shorts] Error: {e}")
            return None

    def generate_from_chapter(self, chapter: dict, chapter_num: int) -> list[Path]:
        """Generate shorts from a chapter."""
        quotes = self.extract_quotes(chapter.get("content", ""))
        videos = []
        for i, quote in enumerate(quotes):
            name = f"short_ch{chapter_num:03d}_{i+1}"
            vid = self.generate_short(chapter.get("title", ""), quote, name)
            if vid:
                videos.append(vid)
        return videos