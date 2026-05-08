#!/usr/bin/env python3
"""Base class for all pipeline nodes."""
from abc import ABC, abstractmethod
from typing import Dict, Any
from pathlib import Path
import json


class PipelineNode(ABC):
    """Base class for DAG pipeline nodes.
    
    Each node:
    - Reads input from disk (previous node's output)
    - Processes
    - Writes output to disk
    - Can be resumed if output already exists and valid
    """

    def __init__(self, run_dir: Path):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    def input_path(self, name: str) -> Path:
        return self.run_dir / f"{name}.json"

    def output_path(self) -> Path:
        return self.run_dir / f"{self.name}_output.json"

    def load_input(self, name: str) -> Dict[str, Any]:
        path = self.input_path(name)
        if not path.exists():
            raise FileNotFoundError(f"Input '{name}' not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_output(self, data: Dict[str, Any]):
        with open(self.output_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def can_resume(self, min_word_count: int = 0) -> bool:
        """Check if output exists and is valid."""
        path = self.output_path()
        if not path.exists():
            return False
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if min_word_count and data.get("word_count", 0) < min_word_count:
                return False
            return True
        except (json.JSONDecodeError, KeyError):
            return False

    @abstractmethod
    def run(self, **kwargs) -> Dict[str, Any]:
        pass
