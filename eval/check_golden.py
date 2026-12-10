"""Check that every golden question's evidence quote survives parsing.

Run with: uv run python eval/check_golden.py
A missing quote means the question is wrong or the parser lost the answer.
"""

from collections import Counter
from functools import cache

from golden import load_questions, squash

from knowledge.config import CORPUS
from knowledge.parse import parse


@cache
def text_of(source: str) -> str:
    return squash(parse(CORPUS / source).text)


questions = load_questions()
problems = []
for q in questions:
    if (q["type"] == "no-answer") != (not q["sources"]):
        problems.append(f"{q['id']}: only no-answer questions should have no sources")
    for source in q["sources"]:
        if not (CORPUS / source["path"]).exists():
            problems.append(f"{q['id']}: missing file {source['path']}")
        elif squash(source["evidence"]) not in text_of(source["path"]):
            problems.append(f"{q['id']}: quote not found in {source['path']}")

print(f"{len(questions)} questions: {dict(Counter(q['type'] for q in questions))}")
print("\n".join(problems) or "All sources check out.")
raise SystemExit(bool(problems))
