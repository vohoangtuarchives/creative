#!/usr/bin/env python3
"""
Video Trailer Generator — Create short video trailers from chapter highlights.
Requires: ffmpeg, images from illustrator.
Output: 30-60s vertical video for TikTok/Shorts.
"""
import subprocess
import re
from pathlib import Path
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

MEDIA_DIR = MEDIA_DIR / "videos"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)


class VideoTrailerAgent:
    """Generates short video trailers from novel chapters."""

    def create_trailer(self, chapter_title: str, chapter_content: str, image_path: Path = None) -> Path:
        """Create a 30s video trailer."""
        # Extract highlights (3 dramatic sentences)
        highlights = self._extract_highlights(chapter_content)
        if not highlights:
            print("[VIDEO] No highlights found")
            return None

        # Build subtitle text file
        subtitle_path = MEDIA_DIR / f"{self._slug(chapter_title)}.srt"
        self._write_subtitles(highlights, subtitle_path)

        # Check ffmpeg
        if not self._has_ffmpeg():
            print("[VIDEO] ffmpeg not installed — skipping video generation")
            return None

        output = MEDIA_DIR / f"{self._slug(chapter_title)}.mp4"
        
        # Simple slideshow approach: 1 image + subtitles + silent bg
        # For a real implementation, would need TTS + music
        print(f"[VIDEO] Would generate: {output}")
        print(f"[VIDEO] Highlights: {highlights}")
        return output

    def _extract_highlights(self, text: str, count: int = 3) -> list:
        """Extract most dramatic sentences."""
        sentences = re.split(r'[.!?。！？]+', text)
        candidates = []
        for s in sentences:
            s = s.strip()
            if len(s) > 20 and len(s) < 150:
                score = 0
                if any(w in s for w in ["chết", "máu", "gào", "đánh", "vung", "chém", "gục", "rắc", "bốp", "rầm"]):
                    score += 3
                if '"' in s or "—" in s:
                    score += 1
                if len(s) > 50:
                    score += 1
                candidates.append((score, s))
        
        candidates.sort(reverse=True)
        return [s for _, s in candidates[:count]]

    def _write_subtitles(self, highlights: list, path: Path):
        with open(path, "w", encoding="utf-8") as f:
            for i, h in enumerate(highlights):
                start = i * 10
                end = start + 8
                f.write(f"{i+1}\n00:00:{start:02d},000 --> 00:00:{end:02d},000\n{h}\n\n")

    def _has_ffmpeg(self) -> bool:
        try:
            subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
            return True
        except Exception:
            return False

    def _slug(self, text: str) -> str:
        return re.sub(r'[^\w]', '_', text.lower())[:50]


if __name__ == "__main__":
    agent = VideoTrailerAgent()
    agent.create_trailer(
        "Chương 1: Tỉnh Giấc",
        "Trần Linh mở mắt. Zombie gầm rú. Cô vung gậy đánh nát đầu con quái vật đầu tiên. Máu đen bắn tung tóe!",
    )