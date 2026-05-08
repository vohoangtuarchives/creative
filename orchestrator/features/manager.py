#!/usr/bin/env python3
"""
Feature Manager - Loads feature flags and orchestrates which features run.
"""
import yaml
from pathlib import Path

from config import BASE_DIR

FLAGS_PATH = BASE_DIR / "feature-flags.yml"


class FeatureManager:
    """Central switchboard for all 16 features."""

    def __init__(self):
        self.flags = self._load_flags()
        self._feature_configs = {}

    def _load_flags(self) -> dict:
        if FLAGS_PATH.exists():
            with open(FLAGS_PATH, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                return data.get("features", {})
        return {}

    def is_enabled(self, name: str) -> bool:
        return self.flags.get(name, False)

    def get_config(self, name: str) -> dict:
        """Get feature-specific config from feature-flags.yml (cached)."""
        if name in self._feature_configs:
            return self._feature_configs[name]
        if FLAGS_PATH.exists():
            with open(FLAGS_PATH, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                cfg = data.get(name, {})
                self._feature_configs[name] = cfg
                return cfg
        return {}

    def reload(self):
        """Reload flags and clear config cache."""
        self.flags = self._load_flags()
        self._feature_configs = {}

    def enabled_features(self) -> list[str]:
        return [k for k, v in self.flags.items() if v]
