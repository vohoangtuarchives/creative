#!/usr/bin/env python3
"""
Novel Pipeline - Orchestrates the novel writing team.
Usage:
    python run_novel.py --init "Tên Truyện"    # Create new novel
    python run_novel.py --next                   # Write next chapter
    python run_novel.py --rebuild                # Rebuild all HTML
"""
import json
import logging
import re
import subprocess
import threading
from pathlib import Path
from datetime import datetime

from config import BASE_DIR, CONTENT_DIR, LOGS_DIR
from llm_client import MultiLLMClient, LLMWrapper
from story_bible import StoryBible
from novel_agents import WorldAgent, CharacterAgent, PlotAgent, ChapterWriterAgent, NovelEditorAgent, SYSTEM_PROMPTS
from features.manager import FeatureManager
from vector_store import NovelVectorStore
from bible_versioning import BibleVersioning
from consistency_checker import ConsistencyChecker
from style_fingerprint import StyleFingerprint
from scene_beats import SceneBeatGenerator, DramaticValidator
from prose_polisher import ProsePolisher

logger = logging.getLogger("novel_pipeline")

NOVELS_DIR = CONTENT_DIR / "novels"
NOVELS_DIR.mkdir(parents=True, exist_ok=True)

# Agent CMS integration
try:
    from agent_cms import AgentOrchestrator, ContentRegistry
    _cms_available = True
except ImportError:
    _cms_available = False


class NovelPipeline:
    """Orchestrates the creation of a serial novel."""

    def __init__(self, novel_slug: str = "default"):
        self.novel_slug = novel_slug
        self.novel_dir = NOVELS_DIR / novel_slug
        self.bible = StoryBible(self.novel_dir)
        self.llm = MultiLLMClient()
        # Tiered LLM wrappers for role-specific tasks
        self.llm_minimax = LLMWrapper(self.llm, "minimax")      # World memory, long context
        self.llm_primary = LLMWrapper(self.llm, "primary")      # GPT-5.5: planning, architecture, editing
        self.llm_deepseek = LLMWrapper(self.llm, "deepseek")    # Logic, consistency, reasoning
        self.llm_kimi = LLMWrapper(self.llm, "fallback")        # Kimi: emotional writing, dialogue

        self.world_agent = WorldAgent(self.llm_minimax)
        self.character_agent = CharacterAgent(self.llm_minimax)
        self.plot_agent = PlotAgent(self.llm_primary)
        self.writer_agent = ChapterWriterAgent(self.llm_kimi, bible=self.bible)
        self.editor_agent = NovelEditorAgent(self.llm_primary)
        self.orchestrator = AgentOrchestrator() if _cms_available else None
        self.registry = ContentRegistry() if _cms_available else None
        if self.orchestrator:
            from agent_cms.orchestrator import AgentCapability
            self.orchestrator.register_agent(AgentCapability(
                name="NovelPipeline",
                can_write=True,
                can_publish=True,
                pipelines=["novel"],
                priority=10,
            ))
        self.features = FeatureManager()
        self._init_feature_agents()

        # Quality layer — tiered by role
        self.vector_store = NovelVectorStore()
        self.bible_versioning = BibleVersioning(self.novel_dir)
        self.consistency_checker = ConsistencyChecker(self.llm_deepseek)
        self.style_fingerprint = StyleFingerprint(self.novel_dir)
        self.scene_generator = SceneBeatGenerator(self.llm_primary)
        self.dramatic_validator = DramaticValidator(self.llm_primary)
        self.prose_polisher = ProsePolisher(self.llm_primary)

    def _init_feature_agents(self):
        if self.features.is_enabled("memory_layers"):
            from features.memory_layers import MemoryLayerManager
            self.memory = MemoryLayerManager()
        else:
            self.memory = None

        if self.features.is_enabled("emotion_engine"):
            from features.emotion_engine import EmotionEngine
            self.emotion = EmotionEngine()
        else:
            self.emotion = None

        if self.features.is_enabled("character_diary"):
            from features.character_diary import CharacterDiaryAgent
            self.diary = CharacterDiaryAgent(self.llm)
        else:
            self.diary = None

        if self.features.is_enabled("bilingual"):
            from features.bilingual import BilingualAgent
            self.translator = BilingualAgent(self.llm)
        else:
            self.translator = None

        if self.features.is_enabled("podcast"):
            from features.media_generators import PodcastGenerator
            cfg = self.features.get_config("podcast")
            self.podcast = PodcastGenerator(voice=cfg.get("voice", "vi-VN-HoaiMyNeural"))
        else:
            self.podcast = None

        if self.features.is_enabled("visual_novel"):
            from features.media_generators import VisualNovelGenerator
            self.visual = VisualNovelGenerator()
        else:
            self.visual = None

    def init_novel(self, title: str, genre: list[str], total_chapters: int = 30, concept: str = ""):
        """Initialize a new novel with full story bible."""
        logger.info(f"=== Initializing novel: {title} ===")

        self.bible.set_meta(title, self.novel_slug, genre, total_chapters)

        # Step 1: World Building
        logger.info("Building world...")
        world_data = self.world_agent.design(concept)
        self.bible.set_world(
            overview=world_data.get("overview", ""),
            time_period=world_data.get("time_period", ""),
            locations=world_data.get("locations", []),
            factions=world_data.get("factions", []),
            rules=world_data.get("rules", []),
        )

        # Step 2: Power System
        logger.info("Designing power system...")
        power_data = self.world_agent.design_power_system()
        self.bible.set_power_system(
            name=power_data.get("name", ""),
            overview=power_data.get("overview", ""),
            ranks=power_data.get("ranks", []),
            abilities=power_data.get("abilities", []),
            resources=power_data.get("resources", []),
        )

        # Step 3: Characters
        logger.info("Designing characters...")
        world_summary = self._summarize_world()
        characters = self.character_agent.design_cast(
            world_summary, self.bible.bible["power_system"]
        )
        for char in characters:
            self.bible.add_character(
                name=char.get("name", "Unknown"),
                role=char.get("role", "supporting"),
                description=char.get("description", ""),
                power_rank=char.get("power_rank", ""),
                traits=char.get("traits", []),
                relationships=char.get("relationships", {}),
            )

        # Step 4: Plot Outline
        logger.info(f"Creating {total_chapters}-chapter outline...")
        plot_data = self.plot_agent.create_outline(
            world_summary, self.bible.bible["characters"], self.bible.bible["power_system"], total_chapters
        )
        self.bible.set_plot_outline(
            synopsis=plot_data.get("synopsis", ""),
            acts=plot_data.get("acts", []),
            chapter_summaries=plot_data.get("chapter_summaries", []),
        )

        self.bible.save()
        logger.info("=== Novel initialized successfully ===")
        return self.bible.bible

    def write_next_chapter(self, target_words: int = 3000, skip_lock: bool = False) -> dict:
        """Write the next chapter in the series."""
        chapter_num = self.bible.bible["meta"]["chapters_written"] + 1
        total = self.bible.bible["meta"]["total_chapters_planned"]

        if chapter_num > total:
            logger.info("Novel already complete!")
            return {}

        # Quality gate check
        if _cms_available:
            from agent_cms.quality_gate import QualityGate
            gate = QualityGate()
            check = gate.check_pipeline("novel")
            if not check["allowed"]:
                logger.warning(f"[QUALITY_GATE] Novel pipeline blocked: {check['reason']}")
                return {}

        # Acquire lock (skip if running in continuous mode)
        if not skip_lock and self.orchestrator:
            if not self.orchestrator.request_work_lock("NovelPipeline", "pipeline:novel", ttl=1800):
                logger.warning("Novel pipeline is locked. Skipping.")
                return {}

        logger.info(f"=== Writing Chapter {chapter_num}/{total} ===")

        try:
            # Build rich context
            context = self.bible.get_context_for_chapter(chapter_num)

            # ── RAG retrieve: enrich context with semantic memory ──
            rag_context = ""
            try:
                plot_outline = self.bible.bible.get("plot_outline", {})
                chapter_summaries = plot_outline.get("chapter_summaries", [])
                if chapter_num <= len(chapter_summaries):
                    query = chapter_summaries[chapter_num - 1]
                else:
                    query = context[:200]

                retrieved_chapters = self.vector_store.retrieve_chapters(
                    self.novel_slug, query, top_k=3
                )
                retrieved_bible = self.vector_store.retrieve_bible(
                    self.novel_slug, query, top_k=3
                )

                rag_context = "\n\n=== NGỮ CẢNH LIÊN QUAN (RAG) ===\n"
                if retrieved_chapters:
                    rag_context += "Các chương liên quan:\n"
                    for r in retrieved_chapters:
                        rag_context += f"- Ch.{r['chapter_number']}: {r['preview'][:200]}...\n"
                if retrieved_bible:
                    rag_context += "\nThông tin thế giới/nhân vật liên quan:\n"
                    for r in retrieved_bible:
                        rag_context += f"- [{r['entry_type']}] {r['name']}: {r['content'][:200]}...\n"

                context = context + rag_context
                logger.info(f"[RAG] Retrieved {len(retrieved_chapters)} chapters, {len(retrieved_bible)} bible entries")
            except Exception as e:
                logger.warning(f"[RAG] Failed: {e}")

            # ── Layer 1: Scene Beats ──
            beats = None
            try:
                logger.info("Generating scene beats...")
                beats = self.scene_generator.generate(context, chapter_num, target_words)
                if beats:
                    logger.info(f"[BEATS] Generated {len(beats)} beats")
                    for b in beats:
                        logger.info(f"  Beat {b.get('beat_number')}: {b.get('type')} ({b.get('target_words')} words)")
            except Exception as e:
                logger.warning(f"[BEATS] Failed: {e}")

            # ── Layer 2: Style Fingerprint ──
            style_addon = ""
            try:
                style_addon = self.style_fingerprint.get_system_addon()
                logger.info("[STYLE] Fingerprint loaded")
            except Exception as e:
                logger.warning(f"[STYLE] Failed: {e}")

            # Step 1: Write draft
            logger.info("Writing draft...")
            draft = self.writer_agent.write(context, chapter_num, target_words, beats=beats, style_addon=style_addon)

            # Step 2: Edit (with RAG context)
            logger.info("Editing chapter...")
            world_summary = self._summarize_world()
            editor_rag = rag_context.replace("=== NGỮ CẢNH LIÊN QUAN (RAG) ===", "CHƯƠNG/BIBLE LIÊN QUAN")
            edited = self.editor_agent.edit(draft, world_summary, editor_rag)

            # Step 2a-polish: Prose enhancement (optional)
            try:
                if self.features.is_enabled("prose_polisher"):
                    logger.info("Polishing prose...")
                    edited = self.prose_polisher.medium_polish(edited, chapter_num)
                    logger.info(f"[POLISH] Prose polished: {len(edited)} chars")
            except Exception as e:
                logger.warning(f"[POLISH] Failed: {e}")

            # Step 2b: Emotion check
            if self.emotion:
                analysis = self.emotion.analyze(edited)
                logger.info(f"[EMOTION] Chapter {chapter_num} tone: {analysis['dominant_tone']}, intensity: {analysis['intensity']:.2f}")

            # ── Step 2c: Consistency check (LLM-as-a-Judge) ──
            try:
                logger.info("Running consistency check...")
                check = self.consistency_checker.check(
                    self.novel_slug, chapter_num, edited, self.bible.bible
                )
                total = check.get("total_score", 40)
                rewrite_needed = check.get("rewrite_needed", False)
                issues = check.get("issues", [])
                logger.info(f"[CONSISTENCY] Score: {total}/40, rewrite={rewrite_needed}")
                if issues:
                    for issue in issues[:3]:
                        logger.info(f"  - {issue}")

                # Auto-rewrite if score too low
                if rewrite_needed and total < 28:
                    logger.warning(f"[CONSISTENCY] Score {total} < 28, triggering rewrite...")
                    rewrite_prompt = f"""Chương này bị biên tập viên chấm điểm thấp ({total}/40).
Vấn đề: {', '.join(issues[:3])}

Hãy VIẾT LẠI toàn bộ chương, khắc phục các vấn đề trên. Giữ nguyên cốt truyện chính.

Nội dung cũ:
{edited[:2000]}...

Viết lại:"""
                    edited = self.llm.generate(rewrite_prompt, system=SYSTEM_PROMPTS.get("chapter_writer", ""), temperature=0.85, max_tokens=2500)
                    logger.info("[CONSISTENCY] Rewrite completed")
            except Exception as e:
                logger.warning(f"[CONSISTENCY] Check failed: {e}")

            # Step 3: Generate recap
            logger.info("Generating recap...")
            recap = self.editor_agent.write_recap(edited, chapter_num)

            # ── Layer 3: Dramatic Validation ──
            try:
                logger.info("Validating dramatic structure...")
                dramatic = self.dramatic_validator.validate(edited, chapter_num)
                logger.info(f"[DRAMATIC] Score: {dramatic.get('total', 0)}/10, passed={dramatic.get('passed', True)}")
                weak = dramatic.get('weak_beats', [])
                if weak:
                    for w in weak[:3]:
                        logger.info(f"  - {w}")
            except Exception as e:
                logger.warning(f"[DRAMATIC] Failed: {e}")

            # Step 4: Save chapter
            chapter_data = {
                "chapter_number": chapter_num,
                "title": self._extract_chapter_title(edited),
                "content": edited,
                "word_count": len(edited.split()),
                "recap": recap,
                "published_at": datetime.now().isoformat(),
                "beats": beats,
                "consistency_score": locals().get("check", {}).get("total_score"),
                "consistency_issues": locals().get("check", {}).get("issues", []),
                "dramatic_score": locals().get("dramatic", {}).get("total"),
            }
            self._save_chapter(chapter_data)

            # ── Layer 4: Update Style Cache ──
            try:
                self.style_fingerprint.add_chapter(edited)
                logger.info("[STYLE] Cache updated")
            except Exception as e:
                logger.warning(f"[STYLE] Cache update failed: {e}")

            # ── Step 4a: Index into vector store ──
            try:
                chars_mentioned = []
                for char in self.bible.bible.get("characters", []):
                    if char.get("name") and char["name"] in edited:
                        chars_mentioned.append(char["name"])
                self.vector_store.index_chapter(
                    self.novel_slug, chapter_num, chapter_data["title"], edited, chars_mentioned
                )
                logger.info("[RAG] Chapter indexed")
            except Exception as e:
                logger.warning(f"[RAG] Index failed: {e}")

            # Step 4b: Character diary (if enabled)
            if self.diary:
                try:
                    chars = self.bible.bible["characters"][:2]
                    for char in chars:
                        entry = self.diary.write_entry(char, edited, mood="reflective")
                        self.diary.save_entry(self.novel_dir, entry, chapter_num)
                        logger.info(f"[DIARY] Entry for {char['name']}: {entry['word_count']} words")
                except Exception as e:
                    logger.warning(f"[DIARY] Failed: {e}")

            # Step 4c: Visual illustrations (if enabled)
            if self.visual:
                try:
                    images = self.visual.generate_for_chapter(chapter_data, chapter_num)
                    if images:
                        logger.info(f"[VISUAL] Generated {len(images)} illustrations")
                except Exception as e:
                    logger.warning(f"[VISUAL] Failed: {e}")

            # Step 4d: Podcast audio (if enabled)
            if self.podcast:
                try:
                    audio = self.podcast.generate(chapter_data["title"], edited[:5000])
                    if audio:
                        logger.info(f"[PODCAST] Audio: {audio}")
                except Exception as e:
                    logger.warning(f"[PODCAST] Failed: {e}")

            # Step 4e: Bilingual translation (if enabled)
            if self.translator:
                try:
                    en_data = self.translator.translate_chapter(chapter_data)
                    logger.info(f"[BILINGUAL] Translated chapter {chapter_num}")
                except Exception as e:
                    logger.warning(f"[BILINGUAL] Failed: {e}")

            # Step 4f: Register in Agent CMS
            if self.registry:
                cid = f"novel:{self.novel_slug}:ch{chapter_num}"
                self.registry.register(
                    content_id=cid,
                    content_type="novel_chapter",
                    slug=f"{self.novel_slug}/chuong-{chapter_num:03d}",
                    title=chapter_data["title"],
                    source_pipeline="novel",
                    word_count=chapter_data["word_count"],
                    file_path=str(self.novel_dir / f"chapter_{chapter_num:03d}.json"),
                    url_path=f"/novel/{self.novel_slug}/chuong-{chapter_num:03d}.html",
                    created_by="ChapterWriterAgent",
                    metadata={"novel_slug": self.novel_slug, "chapter_number": chapter_num}
                )
                self.registry.publish(cid, agent_name="NovelEditorAgent")

            # Step 4g: Enqueue social media for novel (background)
            try:
                from autonomous.job_queue import JobQueue
                q = JobQueue()
                q.enqueue("social_queue", {
                    "source_type": "novel",
                    "novel_title": self.bible.bible['meta']['title'],
                    "chapter_number": chapter_data['chapter_number'],
                    "title": chapter_data['title'],
                    "content": chapter_data.get("content", "")[:1500],
                })
                logger.info("[QUEUE] Novel social post enqueued")
            except Exception as e:
                logger.warning(f"[QUEUE] Novel enqueue failed: {e}")

            # Step 5: Update bible
            self.bible.add_timeline_event(chapter_num, recap)
            self.bible.add_recap(chapter_num, recap)
            self.bible.increment_chapter()

            # Update character statuses if mentioned in chapter
            self._update_character_statuses(edited)

            self.bible.save()

            # ── Step 5b: Bible versioning snapshot ──
            try:
                snap_path = self.bible_versioning.save_snapshot(self.bible.bible)
                logger.info(f"[BIBLE_VERSION] Snapshot saved: {snap_path.name}")
            except Exception as e:
                logger.warning(f"[BIBLE_VERSION] Failed: {e}")

            # Record success
            if self.orchestrator:
                self.orchestrator.record_pipeline_run("novel", success=True, content_count=1)

            # Auto-build Astro site (non-blocking)
            def _build():
                logger.info("[AUTO-BUILD] Triggering Astro build for novel...")
                result = subprocess.run(
                    ["npm", "run", "build"],
                    cwd=str(BASE_DIR / "website"),
                    capture_output=True,
                    text=True,
                )
                if result.returncode != 0:
                    logger.error(f"[AUTO-BUILD] Astro build failed: {result.stderr[:500]}")
                else:
                    logger.info("[AUTO-BUILD] Site rebuilt with Astro.")
            threading.Thread(target=_build, daemon=True).start()

            logger.info(f"=== Chapter {chapter_num} completed: {chapter_data['word_count']} words ===")
            return chapter_data

        except Exception as e:
            logger.exception("Novel pipeline failed")
            if self.orchestrator:
                self.orchestrator.record_pipeline_run("novel", success=False, error=str(e))
            raise
        finally:
            if not skip_lock and self.orchestrator:
                self.orchestrator.release_work_lock("NovelPipeline", "pipeline:novel")

    def _summarize_world(self) -> str:
        w = self.bible.bible["world_setting"]
        p = self.bible.bible["power_system"]
        return f"""Thế giới: {w['overview']}
Hệ thống: {p['name']} - {p['overview']}
Các cấp: {', '.join(p['ranks'])}
"""

    def _extract_chapter_title(self, text: str) -> str:
        """Extract title from chapter header like 'Chương 1: Title'."""
        # Try explicit "Chương N: Title" format
        match = re.search(r'Chương\s+\d+[:：]\s*(.+)', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        # Try next heading line as title (e.g. ## Title or # Title after chapter line)
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if re.search(r'^#+\s*Chương\s+\d+\s*$', line, re.IGNORECASE):
                # Look ahead for next heading
                for j in range(i + 1, min(i + 5, len(lines))):
                    heading_match = re.search(r'^#+\s*(.+)', lines[j])
                    if heading_match:
                        return heading_match.group(1).strip()
        # Extract chapter number for fallback title
        num_match = re.search(r'Chương\s+(\d+)', text, re.IGNORECASE)
        if num_match:
            return f"Chương {num_match.group(1)}"
        return "Chương mới"

    def _save_chapter(self, chapter_data: dict):
        """Save chapter to JSON file."""
        filepath = self.novel_dir / f"chapter_{chapter_data['chapter_number']:03d}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(chapter_data, f, ensure_ascii=False, indent=2)
        logger.info(f"Chapter saved: {filepath}")

    def _update_character_statuses(self, chapter_text: str):
        """Simple heuristic: if character is mentioned with 'chết', 'tử vong', etc."""
        death_keywords = ["chết", "tử vong", "bị giết", "hi sinh", "ngã xuống", "tắt thở"]
        for char in self.bible.bible["characters"]:
            if char.get("status") != "alive":
                continue
            name = char["name"]
            # Check if character name appears near death keywords
            for kw in death_keywords:
                pattern = re.compile(rf'{re.escape(name)}.*?{kw}|{kw}.*?{re.escape(name)}', re.IGNORECASE)
                if pattern.search(chapter_text):
                    logger.warning(f"Character '{name}' may have died in this chapter")
                    # Don't auto-kill; just log. User can manually update bible.
                    break

    def get_progress(self) -> dict:
        meta = self.bible.bible["meta"]
        return {
            "title": meta["title"],
            "chapters_written": meta["chapters_written"],
            "total_planned": meta["total_chapters_planned"],
            "percent": round(meta["chapters_written"] / meta["total_chapters_planned"] * 100, 1) if meta["total_chapters_planned"] else 0,
        }
