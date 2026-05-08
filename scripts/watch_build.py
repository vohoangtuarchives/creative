#!/usr/bin/env python3
"""
File watcher — auto-rebuild Astro site when content changes.
"""
import sys
import time
import subprocess
import threading
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

DEBOUNCE_SECONDS = 5
MIN_BUILD_INTERVAL = 15

BASE_DIR = Path(__file__).parent.parent.resolve()
CONTENT_DIR = BASE_DIR / "content"
WEBSITE_DIR = BASE_DIR / "website"
ARTICLES_SYMLINK_DIR = WEBSITE_DIR / "src" / "content" / "articles"
NOVELS_SYMLINK_DIR = WEBSITE_DIR / "src" / "content" / "novels"

_last_build = 0
_timer = None
_lock = threading.Lock()


def log(msg):
    print(msg, flush=True)


import os

def sync_symlinks():
    """Sync symlinks from content/ to website/src/content/."""
    # Articles
    for f in CONTENT_DIR.glob("*.json"):
        target = ARTICLES_SYMLINK_DIR / f.name
        if not target.exists() and not target.is_symlink():
            try:
                os.symlink(str(f), str(target))
            except Exception:
                pass
    # Novel chapters
    for novel_dir in CONTENT_DIR.glob("novels/*"):
        if not novel_dir.is_dir():
            continue
        slug = novel_dir.name
        slug_dir = NOVELS_SYMLINK_DIR / slug
        if not slug_dir.exists():
            slug_dir.mkdir(parents=True, exist_ok=True)
        # story_bible
        bible = novel_dir / "story_bible.json"
        if bible.exists():
            t = slug_dir / "story_bible.json"
            if not t.exists() and not t.is_symlink():
                try:
                    os.symlink(str(bible), str(t))
                except Exception:
                    pass
        # chapters
        ch_dir = novel_dir / "chapters"
        if ch_dir.exists():
            for ch in ch_dir.glob("*.json"):
                t = slug_dir / ch.name
                if not t.exists() and not t.is_symlink():
                    try:
                        os.symlink(str(ch), str(t))
                    except Exception:
                        pass
        # legacy chapters
        for ch in novel_dir.glob("chapter_*.json"):
            t = slug_dir / ch.name
            if not t.exists() and not t.is_symlink():
                try:
                    os.symlink(str(ch), str(t))
                except Exception:
                    pass

def trigger_build():
    global _last_build
    with _lock:
        now = time.time()
        if now - _last_build < MIN_BUILD_INTERVAL:
            log(f"[{time.strftime('%H:%M:%S')}] ⏭️ Skipping build (too soon)")
            return
        _last_build = now

    log(f"[{time.strftime('%H:%M:%S')}] 🔄 Content changed, rebuilding Astro...")
    try:
        sync_symlinks()
        result = subprocess.run(
            ["npm", "run", "build"],
            cwd=str(WEBSITE_DIR),
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            log(f"[{time.strftime('%H:%M:%S')}] ✅ Build complete.")
        else:
            log(f"[{time.strftime('%H:%M:%S')}] ❌ Build failed: {result.stderr[:500]}")
    except Exception as e:
        log(f"[{time.strftime('%H:%M:%S')}] ❌ Exception: {e}")


def debounced_build():
    global _timer
    with _lock:
        if _timer:
            _timer.cancel()
        _timer = threading.Timer(DEBOUNCE_SECONDS, trigger_build)
        _timer.start()


class ContentHandler(FileSystemEventHandler):
    def on_modified(self, event):
        if event.is_directory:
            return
        if event.src_path.endswith('.json'):
            log(f"[{time.strftime('%H:%M:%S')}] 📝 Modified: {event.src_path}")
            debounced_build()

    def on_created(self, event):
        if event.is_directory:
            return
        if event.src_path.endswith('.json'):
            log(f"[{time.strftime('%H:%M:%S')}] 📄 Created: {event.src_path}")
            debounced_build()


def main():
    handler = ContentHandler()
    observer = Observer()
    observer.schedule(handler, str(CONTENT_DIR), recursive=True)
    observer.start()
    log(f"[{time.strftime('%H:%M:%S')}] 👁️ Watching {CONTENT_DIR} for changes...")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


if __name__ == "__main__":
    main()
