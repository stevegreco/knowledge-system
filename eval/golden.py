"""Shared by the eval scripts: load the golden questions and compare text."""

import json
import re
from pathlib import Path


def load_questions() -> list[dict]:
    return [json.loads(line) for line in (Path(__file__).parent / "golden.jsonl").open()]


def squash(text: str) -> str:
    """Ignore line breaks and bold or italic markers."""
    return re.sub(r"\s+", " ", text.replace("*", ""))
