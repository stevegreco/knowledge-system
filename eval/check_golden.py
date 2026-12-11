"""Check that every golden question's evidence quote survives parsing.

Run with: uv run python eval/check_golden.py
          uv run python eval/check_golden.py golden-okf.jsonl   # the OKF bundle questions
A missing quote means the question is wrong or the parser lost the answer.
"""

import sys
from collections import Counter
from functools import cache

from golden import load_questions, squash

from knowledge.catalogs import CATALOGS
from knowledge.parse import parse

@cache
def text_of(catalog: str, path: str) -> str:
    return squash(parse(CATALOGS[catalog].folder / path, CATALOGS[catalog].cleanup).text)


questions = load_questions(*sys.argv[1:2])
problems = []
for q in questions:
    if (q["type"] == "no-answer") != (not q["sources"]):
        problems.append(f"{q['id']}: only no-answer questions should have no sources")
    for source in q["sources"]:
        catalog = source.get("catalog", "company")  # golden.jsonl is all company, so it leaves this out
        if catalog not in CATALOGS:
            problems.append(f"{q['id']}: unknown catalog {catalog}")
        elif not (CATALOGS[catalog].folder / source["path"]).exists():
            problems.append(f"{q['id']}: missing file {source['path']}")
        elif squash(source["evidence"]) not in text_of(catalog, source["path"]):
            problems.append(f"{q['id']}: quote not found in {source['path']}")

print(f"{len(questions)} questions: {dict(Counter(q['type'] for q in questions))}")
print("\n".join(problems) or "All sources check out.")
raise SystemExit(bool(problems))
