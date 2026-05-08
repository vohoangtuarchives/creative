#!/usr/bin/env python3
"""
Bible Versioning — git-like snapshots for story_bible.json.
Keeps last 50 versions, allows diff between any two versions.
"""
import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional, List

MAX_SNAPSHOTS = 50


class BibleVersioning:
    """Manages versioned snapshots of story bible."""

    def __init__(self, novel_dir: Path):
        self.novel_dir = Path(novel_dir)
        self.snapshots_dir = self.novel_dir / "bible_snapshots"
        self.snapshots_dir.mkdir(exist_ok=True)

    def save_snapshot(self, bible_data: dict) -> Path:
        """Save a new snapshot with timestamp."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        version_num = bible_data.get("meta", {}).get("chapters_written", 0)
        filename = f"story_bible.v{version_num:03d}.{timestamp}.json"
        filepath = self.snapshots_dir / filename
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(bible_data, f, ensure_ascii=False, indent=2)

        self._cleanup_old_snapshots()
        return filepath

    def _cleanup_old_snapshots(self):
        """Keep only MAX_SNAPSHOTS most recent."""
        snapshots = sorted(self.snapshots_dir.glob("story_bible.v*.json"))
        if len(snapshots) > MAX_SNAPSHOTS:
            for old in snapshots[: len(snapshots) - MAX_SNAPSHOTS]:
                old.unlink()

    def list_versions(self) -> List[Path]:
        """List all snapshots newest first."""
        return sorted(self.snapshots_dir.glob("story_bible.v*.json"), reverse=True)

    def get_version(self, version_num: int) -> Optional[dict]:
        """Load a specific version by chapter number."""
        pattern = f"story_bible.v{version_num:03d}.*.json"
        matches = list(self.snapshots_dir.glob(pattern))
        if not matches:
            return None
        latest = sorted(matches)[-1]
        with open(latest, "r", encoding="utf-8") as f:
            return json.load(f)

    def diff_versions(self, v1: int, v2: int) -> dict:
        """Return differences between two bible versions."""
        b1 = self.get_version(v1) or {}
        b2 = self.get_version(v2) or {}
        diff = {"characters_changed": [], "world_changed": False, "plot_changed": False}

        # Simple diff on characters
        chars1 = {c.get("name", ""): c for c in b1.get("characters", [])}
        chars2 = {c.get("name", ""): c for c in b2.get("characters", [])}
        for name in set(chars1.keys()) | set(chars2.keys()):
            if chars1.get(name) != chars2.get(name):
                diff["characters_changed"].append(name)

        diff["world_changed"] = b1.get("world_setting") != b2.get("world_setting")
        diff["plot_changed"] = b1.get("plot_outline") != b2.get("plot_outline")
        return diff
