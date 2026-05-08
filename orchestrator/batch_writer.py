#!/usr/bin/env python3
"""
Batch novel writer — runs the pipeline continuously for N chapters.
Usage: python batch_writer.py --novel ban-truong --count 10
"""
import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from novel_pipeline import NovelPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("batch_writer")


def main():
    parser = argparse.ArgumentParser(description="Batch novel chapter writer")
    parser.add_argument("--novel", default="ban-truong", help="Novel slug")
    parser.add_argument("--count", type=int, default=5, help="Chapters to write")
    parser.add_argument("--words", type=int, default=3500, help="Target words per chapter")
    parser.add_argument("--delay", type=int, default=30, help="Delay seconds between chapters")
    args = parser.parse_args()

    pipeline = NovelPipeline(novel_slug=args.novel)

    for i in range(args.count):
        try:
            logger.info(f"=== Batch run {i+1}/{args.count} ===")
            result = pipeline.write_next_chapter(target_words=args.words, skip_lock=True)
            logger.info(
                f"Chapter {result['chapter_number']} done: "
                f"{result['word_count']} words, "
                f"consistency={result.get('consistency_score', 'N/A')}"
            )
            if i < args.count - 1:
                logger.info(f"Sleeping {args.delay}s...")
                time.sleep(args.delay)
        except Exception as e:
            logger.exception(f"Batch run {i+1} failed: {e}")
            # Continue to next attempt
            time.sleep(args.delay)

    logger.info("Batch complete.")


if __name__ == "__main__":
    main()
