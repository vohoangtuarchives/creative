import json
import logging
import subprocess
import threading
from datetime import datetime
from pathlib import Path

from config import BASE_DIR, CONTENT_DIR, LOGS_DIR
from agents import TopicAgent, WriterAgent, EditorAgent, MediaAgent, SocialAgent, PublisherAgent
from webhook import notify_publish

# Growth features
from autonomous.quality_scorer import QualityScorer
from autonomous.internal_linker import InternalLinker
from autonomous.social_queue import SocialQueueAgent

# Feature manager
from features.manager import FeatureManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOGS_DIR / "pipeline.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("pipeline")

# Agent CMS integration (optional - pipeline works even if CMS fails)
try:
    from agent_cms import AgentOrchestrator, ContentRegistry
    _cms_available = True
except ImportError:
    _cms_available = False


class CreativePipeline:
    def __init__(self):
        self.topic_agent = TopicAgent()
        self.writer_agent = WriterAgent()
        self.editor_agent = EditorAgent()
        self.media_agent = MediaAgent()
        self.publisher_agent = PublisherAgent()
        self.site_generator = SiteGenerator()
        self.orchestrator = AgentOrchestrator() if _cms_available else None
        self.registry = ContentRegistry() if _cms_available else None
        if self.orchestrator:
            from agent_cms.orchestrator import AgentCapability
            self.orchestrator.register_agent(AgentCapability(
                name="PipelineRunner",
                can_write=True,
                can_publish=True,
                pipelines=["blog", "novel"],
                priority=10,
            ))
        self.features = FeatureManager()
        self._init_feature_agents()
        
        # Growth agents
        self.quality_scorer = QualityScorer()
        self.internal_linker = InternalLinker()
        self.social_queue = SocialQueueAgent()

    def _init_feature_agents(self):
        """Initialize feature agents based on flags."""
        from llm_client import MultiLLMClient
        self.llm = MultiLLMClient()

        if self.features.is_enabled("rag_engine"):
            from features.rag_engine import RAGEngine
            self.rag = RAGEngine()
        else:
            self.rag = None

        if self.features.is_enabled("emotion_engine"):
            from features.emotion_engine import EmotionEngine
            self.emotion = EmotionEngine()
        else:
            self.emotion = None

        if self.features.is_enabled("seo_agent"):
            from features.seo_agent import SEOAgent
            self.seo = SEOAgent(self.llm)
        else:
            self.seo = None

        if self.features.is_enabled("bilingual"):
            from features.bilingual import BilingualAgent
            self.translator = BilingualAgent(self.llm)
        else:
            self.translator = None

    def run(self, topic_override: str = None) -> dict:
        logger.info("=== Pipeline started ===")

        # Quality gate check
        if _cms_available:
            from agent_cms.quality_gate import QualityGate
            gate = QualityGate()
            check = gate.check_pipeline("blog")
            if not check["allowed"]:
                logger.warning(f"[QUALITY_GATE] Blog pipeline blocked: {check['reason']}")
                return {}

        # Acquire lock via Agent CMS
        if self.orchestrator:
            if not self.orchestrator.request_work_lock("PipelineRunner", "pipeline:blog", ttl=1800):
                logger.warning("Blog pipeline is locked by another process. Skipping.")
                return {}

        try:
            # Step 1: Topic
            if topic_override:
                topic_data = {
                    "topic": topic_override,
                    "title": topic_override,
                    "angle": "",
                    "tags": ["custom"],
                    "language": "vi",
                    "created_at": datetime.now().isoformat(),
                }
                logger.info(f"Using override topic: {topic_override}")
            else:
                topic_data = self.topic_agent.pick_topic()
                logger.info(f"Topic selected: {topic_data['title']}")

            # Step 2a: RAG augmentation (if enabled)
            if self.rag:
                kb_context = self.rag.retrieve(topic_data.get("topic", ""))
                if kb_context:
                    topic_data["rag_context"] = kb_context
                    logger.info("RAG context added to topic")

            # Step 2b: Write
            draft = self.writer_agent.write(topic_data)
            logger.info(f"Draft written: {draft['word_count']} words")

            # Step 2c: Emotion check (if enabled)
            if self.emotion:
                analysis = self.emotion.analyze(draft.get("content", ""))
                should_adjust, reason = self.emotion.should_adjust(analysis, target_tone="balanced")
                if should_adjust:
                    logger.info(f"[EMOTION] Adjusting tone: {reason}")
                logger.info(f"[EMOTION] Tone: {analysis['dominant_tone']}, score: {analysis['positive_ratio']:.2f}")

            # Step 3: Edit
            article = self.editor_agent.edit(draft)
            logger.info(f"Article edited: slug={article['slug']}")

            # Step 4: Media
            thumbnail = self.media_agent.create_thumbnail(article)
            article["thumbnail"] = thumbnail
            logger.info(f"Thumbnail: {thumbnail}")

            # Step 4b: Quality score check
            try:
                qscore = self.quality_scorer.score(
                    article.get("content", ""),
                    title=article.get("title", ""),
                    meta_desc=article.get("excerpt", ""),
                )
                logger.info(f"[QUALITY] Score: {qscore['total']}/10 — Pass: {qscore['pass']}")
                if not qscore['pass']:
                    logger.warning(f"[QUALITY] Suggestions: {qscore['suggestions']}")
            except Exception as e:
                logger.warning(f"[QUALITY] Scoring failed: {e}")

            # Step 5: Publish
            self.publisher_agent.publish(article, self.site_generator)
            logger.info(f"Published: {article['slug']}")

            # Step 5b: Auto-build Astro site (non-blocking)
            self._trigger_astro_build()

            # Step 5a: Enqueue background jobs (internal link, social, seo, bilingual)
            try:
                from autonomous.job_queue import JobQueue
                q = JobQueue()
                q.enqueue("internal_link", {"slug": article["slug"]})
                q.enqueue("social_queue", {
                    "source_type": "blog",
                    "slug": article["slug"],
                    "title": article["title"],
                    "content": article.get("content", "")[:2000],
                    "tags": article.get("tags", []),
                })
                if self.seo:
                    q.enqueue("seo_optimize", {
                        "slug": article["slug"],
                        "title": article["title"],
                        "content": article.get("content", ""),
                        "excerpt": article.get("excerpt", ""),
                    })
                if self.translator:
                    q.enqueue("bilingual_translate", {
                        "slug": article["slug"],
                        "title": article["title"],
                        "content": article.get("content", ""),
                        "excerpt": article.get("excerpt", ""),
                        "tags": article.get("tags", []),
                    })
                logger.info("[QUEUE] Enqueued background jobs")
            except Exception as e:
                logger.warning(f"[QUEUE] Enqueue failed: {e}")

            # Step 5c: Register in Agent CMS
            if self.registry:
                self.registry.register(
                    content_id=f"article:{article['slug']}",
                    content_type="article",
                    slug=article["slug"],
                    title=article["title"],
                    source_pipeline="blog",
                    word_count=article.get("word_count", 0),
                    file_path=str(CONTENT_DIR / f"{article['slug']}.json"),
                    url_path=f"/{article['slug']}.html",
                    created_by="WriterAgent",
                )
                self.registry.publish(f"article:{article['slug']}", agent_name="PublisherAgent")

            # Step 6: Notify n8n for social posting
            try:
                notify_publish(article)
                logger.info("Webhook sent to n8n")
            except Exception as e:
                logger.warning(f"Webhook failed: {e}")

            # Record success in Agent CMS
            if self.orchestrator:
                self.orchestrator.record_pipeline_run("blog", success=True, content_count=1)

            logger.info("=== Pipeline completed ===")
            return article
        except Exception as e:
            logger.exception("Pipeline failed")
            if self.orchestrator:
                self.orchestrator.record_pipeline_run("blog", success=False, error=str(e))
            raise
        finally:
            if self.orchestrator:
                self.orchestrator.release_work_lock("PipelineRunner", "pipeline:blog")

    def _trigger_astro_build(self):
        """Trigger Astro build in background thread."""
        def _build():
            logger.info("[AUTO-BUILD] Triggering Astro build...")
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

    def rebuild_site(self):
        """Rebuild entire site with Astro."""
        logger.info("Rebuilding site with Astro...")
        result = subprocess.run(
            ["npm", "run", "build"],
            cwd=str(BASE_DIR / "website"),
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            logger.error(f"Astro build failed: {result.stderr}")
        else:
            logger.info("Site rebuilt with Astro.")


if __name__ == "__main__":
    pipeline = CreativePipeline()
    # Rebuild on startup to ensure site exists
    pipeline.rebuild_site()
    # Then run one article
    article = pipeline.run()
    print(f"Published: {article['title']}")
