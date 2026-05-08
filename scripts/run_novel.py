#!/usr/bin/env python3
"""
Entry point for Novel Pipeline.
Usage:
    python run_novel.py --init "Tên Truyện" [--chapters 30] [--genre "mạt thế,sinh tồn,cao võ"]
    python run_novel.py --next [--novel <slug>]
    python run_novel.py --status [--novel <slug>]
    python run_novel.py --rebuild [--novel <slug>]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "orchestrator"))

from novel_pipeline import NovelPipeline


def main():
    parser = argparse.ArgumentParser(description="Creative House Novel Pipeline")
    parser.add_argument("--init", type=str, help="Initialize a new novel with title")
    parser.add_argument("--next", action="store_true", help="Write next chapter")
    parser.add_argument("--status", action="store_true", help="Show novel progress")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild HTML site")
    parser.add_argument("--novel", type=str, default="default", help="Novel slug (default: 'default')")
    parser.add_argument("--chapters", type=int, default=30, help="Total chapters for new novel (default: 30)")
    parser.add_argument("--genre", type=str, default="mạt thế,sinh tồn,cao võ", help="Comma-separated genres")
    parser.add_argument("--words", type=int, default=3000, help="Target words per chapter")
    parser.add_argument("--concept", type=str, default="", help="Story concept/premise")
    parser.add_argument("--batch", type=int, default=1, help="Write N chapters in one run (default: 1)")
    args = parser.parse_args()

    pipeline = NovelPipeline(novel_slug=args.novel)

    if args.init:
        genre_list = [g.strip() for g in args.genre.split(",")]
        bible = pipeline.init_novel(
            title=args.init,
            genre=genre_list,
            total_chapters=args.chapters,
            concept=args.concept,
        )
        print(f"✅ Novel initialized: {bible['meta']['title']}")
        print(f"   Slug: {args.novel}")
        print(f"   Chapters planned: {args.chapters}")
        print(f"   Genres: {', '.join(genre_list)}")

    elif args.next:
        written = 0
        for i in range(args.batch):
            chapter = pipeline.write_next_chapter(target_words=args.words)
            if chapter:
                print(f"✅ Chapter {chapter['chapter_number']} written! ({chapter['word_count']} words)")
                written += 1
            else:
                print("⚠️ No more chapters to write.")
                break
        if written > 0 and args.batch > 1:
            print(f"\n📚 Total chapters written this batch: {written}")

    elif args.status:
        progress = pipeline.get_progress()
        print(f"📖 {progress['title']}")
        print(f"   Progress: {progress['chapters_written']}/{progress['total_planned']} ({progress['percent']}%)")

    elif args.rebuild:
        import subprocess
        result = subprocess.run(
            ["npm", "run", "build"],
            cwd="/opt/creative-house/website",
            capture_output=True,
            text=True,
        )
        print(result.stdout)
        if result.returncode != 0:
            print(f"Build failed: {result.stderr}")
        print("✅ Novel site rebuilt.")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
