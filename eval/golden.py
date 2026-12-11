"""Shared by the eval scripts: load the golden questions and compare text."""

import json
import re
from pathlib import Path


def load_questions(name: str = "golden.jsonl") -> list[dict]:
    """golden.jsonl is about the company catalog. golden-okf.jsonl is about the OKF bundles, and names each source's catalog."""
    return [json.loads(line) for line in (Path(__file__).parent / name).open()]


def squash(text: str) -> str:
    """Ignore line breaks and bold or italic markers."""
    return re.sub(r"\s+", " ", text.replace("*", ""))
