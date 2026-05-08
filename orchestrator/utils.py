"""Shared utilities for the orchestrator package."""
import json
import logging
import re
import shlex
import subprocess
from typing import Optional

logger = logging.getLogger("orchestrator.utils")


class AllProvidersFailed(Exception):
    """Raised when all LLM providers fail to generate a response."""
    pass


def safe_extract_json(text: str) -> dict:
    """Extract a JSON object from LLM response robustly.

    Handles:
    - Markdown code fences (```json ... ```)
    - Leading/trailing noise
    - Fallback to first { ... } block
    - Empty or malformed input
    """
    text = text.strip()
    if not text:
        return {}

    # Strip markdown fences
    if text.startswith("```"):
        # Split by ```, take the second part if it exists
        parts = text.split("```", 2)
        if len(parts) >= 3:
            text = parts[1]
        elif len(parts) == 2:
            text = parts[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()

    # Direct parse attempt
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fallback: find the outermost JSON object
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    # Fallback: find outermost JSON array
    match = re.search(r'\[.*\]', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    logger.warning(f"Failed to parse JSON from LLM response: {text[:200]!r}")
    return {}


def safe_shell_run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Run a subprocess safely without shell=True.

    All arguments must be passed as a list. This prevents shell injection.
    """
    return subprocess.run(args, shell=False, check=True, capture_output=True, **kwargs)


def escape_imagemagick_text(text: str) -> str:
    """Escape text for ImageMagick annotate to avoid syntax issues.

    ImageMagick annotate uses single quotes around the text string.
    We escape single quotes by ending the quoted string, adding an
    escaped quote, and restarting the quoted string.
    """
    # Replace ' with '\''
    return text.replace("'", "'\\''")
