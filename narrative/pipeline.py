#!/usr/bin/env python3
"""
Narrative Pipeline — DAG-based chapter writing system.
Each node reads input from disk, processes, writes output to disk.
Can resume from any node.
"""
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List

from db import NarrativeDB
from memory import CharacterMemorySystem, WorldStateSystem

# Import novel agents from orchestrator for initialization
try:
    import sys
    from pathlib import Path as _Path
    _orch = _Path(__file__).resolve().parent.parent / "orchestrator"
    if str(_orch) not in sys.path:
        sys.path.insert(0, str(_orch))
    from novel_agents import WorldAgent, CharacterAgent, PlotAgent
except ImportError:
    WorldAgent = None
    CharacterAgent = None
    PlotAgent = None

from nodes.all_nodes import (
    ContextBuilderNode,
    BeatPlannerNode,
    WriterNode,
    EditorNode,
    CriticNode,
    MemoryUpdaterNode,
    PublisherNode,
)

logger = logging.getLogger("narrative.pipeline")


class NarrativePipeline:
    """DAG pipeline for writing a single chapter."""

    def __init__(self, novel_slug: str, run_root: Path, db: NarrativeDB, llms: Dict[str, Any], rag_client=None):
        self.novel_slug = novel_slug
        self.db = db
        self.llms = llms  # {"primary": ..., "kimi": ..., "deepseek": ...}
        self.rag = rag_client
        self.run_root = Path(run_root)

    def _run_dir(self, chapter_num: int) -> Path:
        return self.run_root / f"ch{chapter_num:03d}"

    def write_chapter(self, chapter_num: int, target_words: int = 3500, force: bool = False) -> Dict[str, Any]:
        """Run full DAG for one chapter. Can resume if outputs exist."""
        run_dir = self._run_dir(chapter_num)
        run_dir.mkdir(parents=True, exist_ok=True)

        results = {}

        # ── Node 0: Context Builder ──
        print(f"[Pipeline] Node 0: ContextBuilder...", flush=True)
        node0 = ContextBuilderNode(run_dir, self.db, self.rag)
        if not node0.can_resume() or force:
            logger.info(f"[N{chapter_num}] Building context...")
            results["context"] = node0.run(self.novel_slug, chapter_num)
        else:
            results["context"] = node0.load_input("context_builder_output")
            logger.info(f"[N{chapter_num}] Context resumed.")
        print(f"[Pipeline] Node 0 done.", flush=True)

        context = results["context"]

        # ── Node 1: Beat Planner ──
        print(f"[Pipeline] Node 1: BeatPlanner...", flush=True)
        node1 = BeatPlannerNode(run_dir, self.llms["primary"])
        if not node1.can_resume() or force:
            logger.info(f"[N{chapter_num}] Planning beats...")
            results["beats"] = node1.run(context, target_words=target_words)
        else:
            results["beats"] = node1.load_input("beat_planner_output")
            logger.info(f"[N{chapter_num}] Beats resumed.")
        print(f"[Pipeline] Node 1 done. Beats: {len(results['beats'].get('beats', []))}", flush=True)

        beats = results["beats"].get("beats", [])

        # ── Node 2: Writer ──
        print(f"[Pipeline] Node 2: Writer...", flush=True)
        node2 = WriterNode(run_dir, self.llms.get("deepseek", self.llms["primary"]))
        if not node2.can_resume(min_word_count=2000) or force:
            logger.info(f"[N{chapter_num}] Writing draft...")
            results["draft"] = node2.run(context, beats, chapter_num, target_words)
        else:
            results["draft"] = node2.load_input("writer_output")
            logger.info(f"[N{chapter_num}] Draft resumed: {results['draft'].get('word_count')} words")
        print(f"[Pipeline] Node 2 done. Words: {results['draft'].get('word_count')}", flush=True)

        draft = results["draft"]["content"]

        # ── Node 3: Editor ──
        print(f"[Pipeline] Node 3: Editor...", flush=True)
        node3 = EditorNode(run_dir, self.llms["primary"])
        if not node3.can_resume() or force:
            logger.info(f"[N{chapter_num}] Editing...")
            results["edited"] = node3.run(draft, context)
        else:
            results["edited"] = node3.load_input("editor_output")
            logger.info(f"[N{chapter_num}] Editor resumed.")
        print(f"[Pipeline] Node 3 done.", flush=True)

        edited = results["edited"]["content"]

        # Fetch previous chapter content for continuity check
        prev_ch = self.db.get_chapter(self.novel_slug, chapter_num - 1)
        if prev_ch:
            context["previous_chapter_ending"] = prev_ch.content[-800:] if prev_ch.content else prev_ch.recap
        else:
            context["previous_chapter_ending"] = ""

        # ── Node 4: Critic Panel ──
        print(f"[Pipeline] Node 4: Critic...", flush=True)
        node4 = CriticNode(run_dir, self.llms)
        if not node4.can_resume() or force:
            logger.info(f"[N{chapter_num}] Critic panel...")
            results["critic"] = node4.run(edited, context, chapter_num)
        else:
            results["critic"] = node4.load_input("critic_output")
            logger.info(f"[N{chapter_num}] Critic resumed.")
        print(f"[Pipeline] Node 4 done. Passed: {results['critic'].get('passed')}", flush=True)

        critic = results["critic"]

        # Gate: if critic failed, return early
        if not critic.get("passed", False):
            logger.warning(f"[N{chapter_num}] CRITIC REJECTED. Scores: C={critic.get('consistency_score')}/40 D={critic.get('dramatic_score')}/10 CONT={critic.get('continuity_score')}/10")
            return {
                "status": "rejected",
                "chapter_number": chapter_num,
                "critic": critic,
                "edited": edited,
            }

        # ── Node 5: Memory Updater ──
        print(f"[Pipeline] Node 5: MemoryUpdater...", flush=True)
        node5 = MemoryUpdaterNode(run_dir, self.db, self.llms["minimax"])
        if not node5.can_resume() or force:
            logger.info(f"[N{chapter_num}] Updating memories...")
            results["memory"] = node5.run(edited, chapter_num, self.novel_slug)
        else:
            results["memory"] = node5.load_input("memory_updater_output")
            logger.info(f"[N{chapter_num}] Memory resumed.")
        print(f"[Pipeline] Node 5 done.", flush=True)

        # ── Node 6: Publisher ──
        print(f"[Pipeline] Node 6: Publisher...", flush=True)
        node6 = PublisherNode(run_dir, self.db)
        if not node6.can_resume() or force:
            logger.info(f"[N{chapter_num}] Publishing...")
            # Generate recap
            recap_prompt = f"Tóm tắt chương sau thành 2-3 câu:\n\n{edited[:2000]}..."
            recap = self.llms["primary"].generate(recap_prompt, temperature=0.5, max_tokens=200)
            results["published"] = node6.run(
                edited, chapter_num, self.novel_slug,
                recap=recap,
                beats=beats,
                consistency_score=critic.get("consistency_score", 0),
                dramatic_score=critic.get("dramatic_score", 0.0),
            )
        else:
            results["published"] = node6.load_input("publisher_output")
            logger.info(f"[N{chapter_num}] Publisher resumed.")
        print(f"[Pipeline] Node 6 done.", flush=True)

        logger.info(f"[N{chapter_num}] COMPLETE. Words: {len(edited.split())}, Consistency: {critic.get('consistency_score')}, Dramatic: {critic.get('dramatic_score')}")

        return {
            "status": "published",
            "chapter_number": chapter_num,
            "word_count": len(edited.split()),
            "consistency_score": critic.get("consistency_score"),
            "dramatic_score": critic.get("dramatic_score"),
        }


class NovelInitializer:
    """Initializes a new novel with full story bible using LLM agents."""

    def __init__(self, db: NarrativeDB, llms: Dict[str, Any]):
        self.db = db
        self.llms = llms

    def init_novel(self, slug: str, title: str, genre: List[str], total_chapters: int = 30, concept: str = "") -> Dict[str, Any]:
        """Create a new novel with full story bible, save to DB and file."""
        from pathlib import Path as _Path
        import json
        from datetime import datetime

        # Ensure novel exists in DB
        novel = self.db.get_novel(slug)
        if not novel:
            self.db.create_novel(slug, title, genre, total_chapters)
            logger.info(f"[INIT] Novel created in DB: {slug}")

        # Use agents if available
        if WorldAgent is None:
            logger.warning("[INIT] WorldAgent not available, creating minimal bible.")
            bible = self._minimal_bible(slug, title, genre, total_chapters)
        else:
            bible = self._full_bible(slug, title, genre, total_chapters, concept)

        # Save characters to DB
        for char in bible.get("characters", []):
            name = char.get("name", "")
            if not name:
                continue
            chars = self.db.get_characters(slug)
            if any(c.name == name for c in chars):
                continue
            self.db.create_character(
                novel_slug=slug,
                name=name,
                role=char.get("role", "supporting"),
                description=char.get("description", ""),
                core_traits=char.get("traits", []),
            )

        logger.info(f"[INIT] Novel initialized in DB: {slug}")
        return bible

    def _minimal_bible(self, slug: str, title: str, genre: List[str], total_chapters: int) -> Dict[str, Any]:
        import json
        from datetime import datetime
        return {
            "meta": {
                "title": title,
                "slug": slug,
                "genre": genre,
                "total_chapters_planned": total_chapters,
                "chapters_written": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
            },
            "world_setting": {"overview": "", "time_period": "", "locations": [], "factions": [], "rules": []},
            "power_system": {"name": "", "overview": "", "ranks": [], "abilities": [], "resources": []},
            "characters": [],
            "plot_outline": {"synopsis": "", "acts": [], "chapter_summaries": []},
            "timeline": [],
            "recaps": [],
            "notes": [],
        }

    def _full_bible(self, slug: str, title: str, genre: List[str], total_chapters: int, concept: str) -> Dict[str, Any]:
        import json
        from datetime import datetime

        llm = self.llms.get("minimax") or self.llms.get("primary")
        world_agent = WorldAgent(llm)
        character_agent = CharacterAgent(llm)
        plot_agent = PlotAgent(self.llms.get("primary") or llm)

        # World building
        world_data = world_agent.design(concept)
        power_data = world_agent.design_power_system()

        # Characters
        world_summary = world_data.get("overview", "")
        characters = character_agent.design_cast(world_summary, power_data)

        # Plot
        plot_data = plot_agent.create_outline(world_summary, characters, power_data, total_chapters)

        return {
            "meta": {
                "title": title,
                "slug": slug,
                "genre": genre,
                "total_chapters_planned": total_chapters,
                "chapters_written": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
            },
            "world_setting": {
                "overview": world_data.get("overview", ""),
                "time_period": world_data.get("time_period", ""),
                "locations": world_data.get("locations", []),
                "factions": world_data.get("factions", []),
                "rules": world_data.get("rules", []),
            },
            "power_system": {
                "name": power_data.get("name", ""),
                "overview": power_data.get("overview", ""),
                "ranks": power_data.get("ranks", []),
                "abilities": power_data.get("abilities", []),
                "resources": power_data.get("resources", []),
            },
            "characters": characters,
            "plot_outline": {
                "synopsis": plot_data.get("synopsis", ""),
                "acts": plot_data.get("acts", []),
                "chapter_summaries": plot_data.get("chapter_summaries", []),
            },
            "timeline": [],
            "recaps": [],
            "notes": [],
        }


class MultiNovelOrchestrator:
    """Manages multiple novels running in parallel."""

    def __init__(self, db: NarrativeDB, llms: Dict[str, Any], run_root: Path):
        self.db = db
        self.llms = llms
        self.run_root = Path(run_root)
        self.pipelines: Dict[str, NarrativePipeline] = {}
        self.initializer = NovelInitializer(db, llms)

    def add_novel(self, slug: str, title: str, genre: List[str], total_chapters: int = 300, template_id: Optional[str] = None, initialize: bool = False):
        """Create a new novel instance. If initialize=True, generates full story bible."""
        novel = self.db.get_novel(slug)
        if not novel:
            self.db.create_novel(slug, title, genre, total_chapters, template_id)
            logger.info(f"[ORCH] Novel created: {slug}")

        if initialize:
            self.initializer.init_novel(slug, title, genre, total_chapters)

        self.pipelines[slug] = NarrativePipeline(
            novel_slug=slug,
            run_root=self.run_root / slug,
            db=self.db,
            llms=self.llms,
        )

    def run_chapter(self, slug: str, chapter_num: Optional[int] = None) -> Dict[str, Any]:
        """Run one chapter for a novel."""
        if slug not in self.pipelines:
            raise ValueError(f"Novel '{slug}' not found. Call add_novel() first.")

        pipeline = self.pipelines[slug]
        if chapter_num is None:
            chapter_num = self.db.get_latest_chapter_number(slug) + 1

        return pipeline.write_chapter(chapter_num)

    def run_batch(self, slug: str, count: int = 5):
        """Run multiple chapters sequentially."""
        results = []
        for _ in range(count):
            result = self.run_chapter(slug)
            results.append(result)
            if result.get("status") != "published":
                logger.warning(f"[ORCH] Batch stopped at chapter {result['chapter_number']}")
                break
        return results


if __name__ == "__main__":
    print("Narrative Pipeline loaded.")
