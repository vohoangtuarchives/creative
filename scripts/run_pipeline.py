#!/usr/bin/env python3
"""
Entry point to run the Creative House content pipeline.
Usage:
    python run_pipeline.py              # Generate one random article
    python run_pipeline.py --rebuild    # Rebuild site from existing articles
    python run_pipeline.py --topic "..." # Generate article on specific topic
"""
import argparse
import sys
from pathlib import Path

# Add orchestrator to path
sys.path.insert(0, str(Path(__file__).parent.parent / "orchestrator"))

from pipeline import CreativePipeline
from autonomous.smart_scheduler import SmartScheduler


def main():
    parser = argparse.ArgumentParser(description="Creative House Pipeline")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild site only")
    parser.add_argument("--topic", type=str, help="Specific topic to write about")
    parser.add_argument("--force", action="store_true", help="Bypass scheduler")
    args = parser.parse_args()

    pipeline = CreativePipeline()

    if args.rebuild:
        pipeline.rebuild_site()
        print("✅ Site rebuilt successfully.")
        return

    # Smart scheduler check
    if not args.force:
        scheduler = SmartScheduler()
        if not scheduler.should_run("blog"):
            print("⏸️  Smart Scheduler: Skip this cycle (off-peak or API cooldown)")
            return

    if args.topic:
        article = pipeline.run(topic_override=args.topic)
        if article:
            print(f"✅ Published: {article['title']}")
    else:
        article = pipeline.run()
        if article:
            print(f"✅ Published: {article['title']}")
            print(f"   Slug: {article['slug']}")
            print(f"   Words: {article['word_count']}")
            print(f"   Read time: {article['read_time']} min")


if __name__ == "__main__":
    main()
