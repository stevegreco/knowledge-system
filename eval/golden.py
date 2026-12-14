"""Shared by the eval scripts: load the golden questions, compare text, call the API, and save reports."""

import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

from knowledge.config import API_URL

EVAL = Path(__file__).parent


def load_questions(name: str = "golden.jsonl") -> list[dict]:
    """golden.jsonl is about the company catalog. golden-okf.jsonl is about the OKF bundles, and names each source's catalog."""
    return [json.loads(line) for line in (EVAL / name).open()]


def squash(text: str) -> str:
    """Ignore line breaks and bold or italic markers."""
    return re.sub(r"\s+", " ", text.replace("*", ""))


def call(path: str, user: str, body: dict | None = None) -> dict | list:
    """The API's reply as the given test user: a POST with a body, a GET without one. The log names the caller eval."""
    headers = {"Content-Type": "application/json", "X-User": user, "X-Caller": "eval"}
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(API_URL + path, data, headers), timeout=120) as response:
        return json.load(response)


def save_report(name: str, text: str) -> Path:
    """Writes eval/results/NAME.md."""
    path = EVAL / f"results/{name}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text)
    return path
