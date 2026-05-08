import json
import logging
import random
import re
import hashlib
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import BASE_DIR, CONTENT_DIR, MEDIA_DIR, OUTPUT_DIR, SITE_LANGUAGE
from llm_client import MultiLLMClient
from utils import safe_extract_json, safe_shell_run

try:
    from autonomous.prompt_evolution import PromptEvolution
    _evo_available = True
except ImportError:
    _evo_available = False

try:
    from autonomous.illustrator import IllustratorAgent
    _illustrator_available = True
except ImportError:
    _illustrator_available = False

logger = logging.getLogger("orchestrator.agents")


def _get_writer_system(language: str = "vi") -> str:
    """Get evolved or default writer system prompt."""
    lang = "tiếng Việt" if language == "vi" else "English"
    base = (
        f"Bạn là một nhà báo và blogger chuyên nghiệp. "
        f"Viết bằng {lang}, phong cách rõ ràng, cuốn hút, có cấu trúc tốt."
    )
    if _evo_available:
        try:
            evo = PromptEvolution("blog_writer")
            evolved = evo.get_active_prompt_text()
            if evolved and evolved != base:
                return evolved
        except Exception:
            logger.warning("PromptEvolution failed for blog_writer, using default")
    return base


class TopicAgent:
    """Chọn chủ đề hoặc tạo ý tưởng mới cho bài viết."""

    VI_TOPICS = [
        "Công nghệ AI và tương lai của lao động",
        "Du lịch bụi ở Đông Nam Á",
        "Cách sống tối giản trong thành phố",
        "Lịch sử ẩm thực Việt Nam",
        "Khởi nghiệp với vốn 0 đồng",
        "Tâm lý học hạnh phúc",
        "Thiên văn học cho ngườ mới bắt đầu",
        "Nghệ thuật viết lách thế kỷ 21",
        "Thể thao và sức khỏe tinh thần",
        "Văn hóa đường phố và nghệ thuật graffiti",
        "Lập trình cho ngườ không chuyên",
        "Phát triển bản thân qua thói quen",
        "Kiến trúc xanh và bền vững",
        "Âm nhạc điện tử và văn hóa underground",
        "Khoa học về giấc ngủ",
    ]

    EN_TOPICS = [
        "The future of remote work",
        "How AI is reshaping creativity",
        "Minimalism in modern cities",
        "The science of habits",
        "Street food cultures around the world",
        "Space exploration in the 2020s",
        "The psychology of decision making",
        "Sustainable architecture trends",
        "Indie game development journey",
        "Digital nomad lifestyle",
    ]

    def __init__(self, client: Optional[MultiLLMClient] = None):
        self.client = client or MultiLLMClient()
        self.topics = self.VI_TOPICS if SITE_LANGUAGE == "vi" else self.EN_TOPICS

    def pick_topic(self) -> dict:
        topic = random.choice(self.topics)
        # Dùng LLM để mở rộng góc nhìn
        lang = "tiếng Việt" if SITE_LANGUAGE == "vi" else "English"
        prompt = (
            f"Chủ đề: {topic}\n"
            f"Hãy tạo một góc nhìn thú vị, cụ thể cho bài viết blog bằng {lang}. "
            f"Trả về JSON với keys: title (tựa đề hấp dẫn), angle (góc nhìn), tags (list 3-5 tag).\n"
            f"Chỉ trả về JSON thuần, không markdown."
        )
        raw = self.client.generate(prompt, temperature=0.9)
        data = safe_extract_json(raw)
        if not data or not isinstance(data, dict):
            data = {
                "title": topic,
                "angle": "Góc nhìn tổng quan",
                "tags": ["blog", "creative"],
            }
        data["topic"] = topic
        data["language"] = SITE_LANGUAGE
        data["created_at"] = datetime.now().isoformat()
        return data


class WriterAgent:
    """Viết bài chi tiết từ chủ đề đã chọn."""

    def __init__(self, client: Optional[MultiLLMClient] = None):
        self.client = client or MultiLLMClient()

    def write(self, topic_data: dict) -> dict:
        lang = "tiếng Việt" if topic_data.get("language") == "vi" else "English"
        title = topic_data.get("title", topic_data["topic"])
        angle = topic_data.get("angle", "")
        system = _get_writer_system(topic_data.get("language", "vi"))
        prompt = (
            f"Viết một bài blog dài khoảng 800-1200 từ về chủ đề: {title}\n"
            f"Góc nhìn: {angle}\n"
            f"Yêu cầu:\n"
            f"1. Có tiêu đề hấp dẫn\n"
            f"2. Mở bài gây chú ý\n"
            f"3. Thân bài có 3-4 phần với tiêu đề phụ\n"
            f"4. Kết bài ấn tượng\n"
            f"5. Giọng văn thân thiện, chuyên nghiệp\n"
            f"\nViết ở định dạng Markdown."
        )
        content = self.client.generate(prompt, system=system, temperature=0.8)
        # Extract title from markdown h1 if present
        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        if title_match:
            title = title_match.group(1).strip()
        return {
            **topic_data,
            "title": title,
            "content": content,
            "word_count": len(content.split()),
        }


class EditorAgent:
    """Biên tập, SEO, tạo metadata."""

    def __init__(self, client: Optional[MultiLLMClient] = None):
        self.client = client or MultiLLMClient()

    def edit(self, draft: dict) -> dict:
        content = draft["content"]
        # Generate excerpt
        lang = "tiếng Việt" if draft.get("language") == "vi" else "English"
        prompt = (
            f"Viết một đoạn tóm tắt (excerpt) ngắn gọn, hấp dẫn trong 2-3 câu "
            f"cho bài viết sau bằng {lang}:\n\n"
            f"{content[:2000]}..."
        )
        excerpt = self.client.generate_fast(prompt, temperature=0.6).strip().strip('"')
        # Generate SEO slug
        slug = self._slugify(draft["title"])
        # Read time estimate
        read_time = max(1, round(draft.get("word_count", 0) / 200))
        return {
            **draft,
            "excerpt": excerpt,
            "slug": slug,
            "read_time": read_time,
            "edited_at": datetime.now().isoformat(),
        }

    @staticmethod
    def _slugify(text: str) -> str:
        text = text.lower()
        text = re.sub(r'[^\w\s-]', '', text)
        text = re.sub(r'[-\s]+', '-', text)
        return text.strip('-')[:80]


class MediaAgent:
    """Tạo media đơn giản (thumbnail, social image).
    Sử dụng Cloudflare AI (SDXL/Dreamshaper) để tạo ảnh AI,
    fallback về ImageMagick gradient nếu AI lỗi.
    """

    def __init__(self):
        self.media_dir = MEDIA_DIR
        if _illustrator_available:
            self.illustrator = IllustratorAgent()
        else:
            self.illustrator = None

    def create_thumbnail(self, article: dict) -> Optional[str]:
        import subprocess
        slug = article["slug"]
        output_path = self.media_dir / f"{slug}.png"
        title = article["title"]
        lang = article.get("language", "vi")
        subtitle = "Creative House" if lang == "en" else "Nhà Sáng Tạo"
        display_title = title[:70] + "..." if len(title) > 70 else title

        # 1. Try AI-generated thumbnail first
        ai_path = None
        if self.illustrator:
            try:
                ai_path = self.illustrator.generate_blog_thumbnail(article)
            except Exception as e:
                print(f"[MEDIA] AI thumbnail failed: {e}, falling back to gradient")

        if ai_path and ai_path.exists():
            # Crop AI image to 16:9 blog thumbnail aspect ratio, keep original resolution
            try:
                safe_shell_run([
                    "convert", str(ai_path),
                    "-gravity", "center",
                    "-crop", "1024x576+0+0",
                    "+repage",
                    str(output_path),
                ])
                logger.info(f"[MEDIA] AI thumbnail (no text): {output_path}")
                return f"/media/{slug}.png"
            except (subprocess.CalledProcessError, FileNotFoundError) as e:
                logger.warning(f"[MEDIA] AI thumbnail crop failed: {e}, copying raw")
                try:
                    safe_shell_run(["cp", str(ai_path), str(output_path)])
                except Exception:
                    pass
                return f"/media/{slug}.png"

        # 2. Fallback: ImageMagick gradient + text
        gradients = [
            "#1a1a2e-#16213e", "#0f3460-#533483", "#e94560-#16213e",
            "#2c3e50-#4ca1af", "#8e44ad-#3498db", "#c0392b-#8e44ad",
            "#16a085-#2c3e50", "#d35400-#c0392b", "#1e3c72-#2a5298",
            "#141e30-#243b55", "#000428-#004e92", "#2b32b2-#1488cc",
        ]
        gradient = random.choice(gradients)
        c1, c2 = gradient.split("-")

        try:
            safe_shell_run([
                "convert", "-size", "1200x630", f"gradient:{c1}-{c2}",
                "-font", "DejaVu-Sans",
                "-pointsize", "52", "-fill", "white", "-gravity", "center",
                "-annotate", "+0+0", display_title,
                "-pointsize", "22", "-fill", "rgba(255,255,255,0.7)",
                "-annotate", "+0+140", subtitle,
                "-stroke", "rgba(255,255,255,0.1)", "-strokewidth", "2",
                "-draw", "line 100,315 1100,315",
                str(output_path),
            ])
            return f"/media/{slug}.png"
        except (subprocess.CalledProcessError, FileNotFoundError):
            try:
                safe_shell_run([
                    "convert", "-size", "1200x630", f"gradient:{c1}-{c2}",
                    "-pointsize", "48", "-fill", "white", "-gravity", "center",
                    "-annotate", "+0+0", display_title,
                    "-pointsize", "20", "-fill", "#cccccc",
                    "-annotate", "+0+130", subtitle,
                    str(output_path),
                ])
                return f"/media/{slug}.png"
            except (subprocess.CalledProcessError, FileNotFoundError):
                return None


class SocialAgent:
    """Tạo content cho social media từ bài viết."""

    def __init__(self, client: Optional[MultiLLMClient] = None):
        self.client = client or MultiLLMClient()

    def create_facebook_content(self, article: dict) -> dict:
        """Tạo caption và quote cho Facebook post."""
        prompt = (
            f"Từ bài viết sau, hãy tạo:\n"
            f"1. Một caption ngắn gọn (3-4 câu) hấp dẫn để đăng Facebook, kèm CTA đọc tiếp\n"
            f"2. Một quote hay nhất từ bài viết (1 câu)\n"
            f"3. 3-5 hashtags phù hợp\n"
            f"Tiêu đề bài: {article['title']}\n"
            f"Nội dung: {article['content'][:2000]}...\n\n"
            f"Trả về JSON với keys: caption, quote, hashtags"
        )
        raw = self.client.generate(prompt, temperature=0.8)
        data = safe_extract_json(raw)
        if not data or not isinstance(data, dict):
            data = {
                "caption": article['excerpt'][:200],
                "quote": article['title'],
                "hashtags": ["#creative", "#blog"],
            }
        return {
            "caption": data.get("caption", ""),
            "quote": data.get("quote", ""),
            "hashtags": data.get("hashtags", []),
            "url": f"https://tuzy.vn/{article['slug']}.html",
        }

    def create_quote_card(self, article: dict, social: dict) -> Optional[str]:
        """Tạo ảnh quote card cho Facebook."""
        slug = article["slug"]
        quote = social.get("quote", article["title"])[:120]
        output_path = BASE_DIR / "social" / f"{slug}-quote.png"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        gradients = [
            "#1a1a2e-#16213e", "#0f3460-#533483", "#e94560-#16213e",
            "#2c3e50-#4ca1af", "#8e44ad-#3498db", "#141e30-#243b55",
        ]
        c1, c2 = random.choice(gradients).split("-")

        try:
            safe_shell_run([
                "convert", "-size", "1200x630", f"gradient:{c1}-{c2}",
                "-pointsize", "42", "-fill", "white", "-gravity", "center",
                "-annotate", "+0+0", quote,
                "-pointsize", "20", "-fill", "rgba(255,255,255,0.6)",
                "-annotate", "+0+180", "— Creative House",
                str(output_path),
            ])
            return str(output_path)
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None


class PublisherAgent:
    """Xuất bản: lưu file, tạo HTML."""

    def __init__(self):
        self.content_dir = CONTENT_DIR
        self.output_dir = OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save_article(self, article: dict) -> Path:
        slug = article["slug"]
        filepath = self.content_dir / f"{slug}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(article, f, ensure_ascii=False, indent=2)
        return filepath

    def publish(self, article: dict, site_generator):
        self.save_article(article)
        # Rebuild site from all articles to ensure index is complete
        site_generator.articles = []
        for filepath in sorted(self.content_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    site_generator.add_article(json.load(f))
            except Exception as e:
                logger.warning(f"[PUBLISHER] Failed to load {filepath}: {e}")
        site_generator.build()
