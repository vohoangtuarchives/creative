#!/usr/bin/env python3
"""
MiniMax Client — Text + Image + Music generation.
API: https://api.minimax.io/v1
"""
import os
import base64
import requests
from typing import List, Optional


class MiniMaxClient:
    """Client for MiniMax API (text, image, music)."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("LLM_MINIMAX_API_KEY", "")
        self.base_url = "https://api.minimax.io/v1"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def generate_text(
        self,
        prompt: str,
        system: str = "",
        model: str = "MiniMax-M2.7",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        timeout: int = 120,
    ) -> str:
        """Generate text via chat completions."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        resp = requests.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            headers=self.headers,
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        # Strip <think> tags
        import re
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
        return content

    def generate_image(
        self,
        prompt: str,
        model: str = "image-01",
        aspect_ratio: str = "16:9",
        n: int = 1,
        response_format: str = "url",  # "url" | "base64"
        timeout: int = 60,
    ) -> List[str]:
        """Generate images from text prompt.
        Returns list of URLs or base64 strings.
        """
        payload = {
            "model": model,
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "n": n,
            "response_format": response_format,
        }
        resp = requests.post(
            f"{self.base_url}/image_generation",
            json=payload,
            headers=self.headers,
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()

        if response_format == "url":
            return data.get("data", {}).get("image_urls", [])
        else:
            return data.get("data", {}).get("image_base64", [])

    def generate_music(
        self,
        prompt: str,
        model: str = "music-01",
        duration: int = 60,
        timeout: int = 120,
    ) -> str:
        """Generate music from text prompt.
        Returns URL to audio file.
        """
        payload = {
            "model": model,
            "prompt": prompt,
            "duration": duration,
        }
        resp = requests.post(
            f"{self.base_url}/music_generation",
            json=payload,
            headers=self.headers,
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("data", {}).get("audio_url", "")


if __name__ == "__main__":
    import sys

    client = MiniMaxClient()
    if len(sys.argv) > 1 and sys.argv[1] == "image":
        urls = client.generate_image(
            "A dark Vietnamese mountain village at dawn, horror atmosphere",
            aspect_ratio="16:9",
        )
        print("Image URLs:", urls)
    else:
        text = client.generate_text(
            "Viết một câu mở đầu chương truyện kinh dị Tây Bắc, tối đa 15 từ.",
            system="Bạn là nhà văn tiểu thuyết Việt Nam.",
            max_tokens=500,
        )
        print("Text:", text)
