#!/usr/bin/env python3
"""
Background Worker — Processes async jobs from the job queue.
Jobs: internal_link, social_queue, seo_optimize, bilingual_translate
"""
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from autonomous.job_queue import JobQueue


class Worker:
    """Background worker for async tasks."""

    def __init__(self):
        self.queue = JobQueue()
        self.running = True
        self._handlers = {
            "internal_link": self._handle_internal_link,
            "social_queue": self._handle_social_queue,
            "seo_optimize": self._handle_seo_optimize,
            "bilingual_translate": self._handle_bilingual_translate,
        }

    def _handle_internal_link(self, payload: dict):
        from autonomous.internal_linker import InternalLinker
        linker = InternalLinker()
        linker.load_articles()
        linker.build_index()
        count = linker.process_all()
        return f"Updated {count} articles with internal links"

    def _handle_social_queue(self, payload: dict):
        from autonomous.social_queue import SocialQueueAgent
        agent = SocialQueueAgent()
        source_type = payload.get("source_type", "blog")
        if source_type == "blog":
            result = agent.from_blog(payload)
        elif source_type == "novel":
            result = agent.from_novel_chapter(payload, payload.get("novel_title", ""))
        else:
            return "Unknown source_type"
        return f"Queued {len(result.get('posts', []))} social posts"

    def _handle_seo_optimize(self, payload: dict):
        from features.seo_agent import SEOAgent
        from llm_client import MultiLLMClient
        from config import OUTPUT_DIR
        seo = SEOAgent(MultiLLMClient())
        slug = payload.get("slug", "")
        html_path = OUTPUT_DIR / f"{slug}.html"
        if not html_path.exists():
            return f"HTML not found: {html_path}"
        result = seo.optimize_page(html_path, payload)
        return f"SEO optimized: title grade {result['title_analysis']['grade']}"

    def _handle_bilingual_translate(self, payload: dict):
        from features.bilingual import BilingualAgent
        from llm_client import MultiLLMClient
        translator = BilingualAgent(MultiLLMClient())
        slug = payload.get("slug", "")
        en_data = translator.translate_article(payload)
        en_path = translator.build_english_page(slug, en_data, payload)
        return f"English page: {en_path}"

    def process_one(self) -> bool:
        """Process one job. Returns True if a job was processed."""
        job = self.queue.dequeue(list(self._handlers.keys()))
        if not job:
            return False

        job_id = job["id"]
        job_type = job["job_type"]
        payload = job["payload"]

        print(f"[WORKER] Processing job #{job_id}: {job_type}")
        try:
            handler = self._handlers.get(job_type)
            if not handler:
                raise ValueError(f"Unknown job type: {job_type}")

            result = handler(payload)
            self.queue.complete(job_id, success=True)
            print(f"[WORKER] Job #{job_id} completed: {result}")
            return True

        except Exception as e:
            error_msg = f"{e}\n{traceback.format_exc()}"
            print(f"[WORKER] Job #{job_id} failed: {e}")

            if job.get("retries", 0) < 2:
                self.queue.retry(job_id)
                print(f"[WORKER] Job #{job_id} requeued for retry")
            else:
                self.queue.complete(job_id, success=False, error=error_msg)
                print(f"[WORKER] Job #{job_id} permanently failed")
            return True

    def run(self, poll_interval: int = 5):
        """Main worker loop."""
        print(f"[WORKER] Started. Polling every {poll_interval}s.")
        while self.running:
            processed = self.process_one()
            if not processed:
                time.sleep(poll_interval)
            else:
                # Small pause between jobs to avoid hammering APIs
                time.sleep(1)

    def stop(self):
        self.running = False


def main():
    worker = Worker()
    try:
        worker.run()
    except KeyboardInterrupt:
        print("\n[WORKER] Stopping...")
        worker.stop()


if __name__ == "__main__":
    main()
