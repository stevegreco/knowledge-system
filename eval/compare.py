"""The retrieval modes side by side on the golden questions.

Run with: uv run python eval/compare.py            # the free modes; writes eval/results/v2-retrieval.md
          uv run python eval/compare.py --claude   # adds rewrite and rerank, about 6 cents and 2 minutes;
                                                   # writes eval/results/v3-retrieval.md

A hit means the passage with the evidence is in the top k (see retrieval.py).
The top 30 column is the ceiling for a reranker: it can only reorder what the search found.
"""

import sys
from statistics import median

from golden import load_questions
from retrieval import K, found, is_document, is_passage

from knowledge.config import CANDIDATES, EMBEDDING_MODEL, HELPER_MODEL, REWRITES, ROOT, RRF_K, USERS
from knowledge.embed import embed_query
from knowledge.retrieve import CLAUDE_MODES, FREE_MODES, retrieve
from knowledge.search import connect
from knowledge.usage import track

DEPTHS = (K, 10, CANDIDATES)
PICKED = 10  # how many the reranker picks, so it has no top 30
MODES = FREE_MODES + (CLAUDE_MODES if "--claude" in sys.argv else ())

questions = [q for q in load_questions() if q["type"] != "no-answer"]
vectors = [embed_query(q["question"]) for q in questions]
results = {}
with connect() as conn, track("eval", "compare"):
    for mode in MODES:
        depth = PICKED if mode == "rerank" else CANDIDATES
        for _ in range(2 if mode in FREE_MODES else 1):  # the first round warms the cache
            results[mode] = [retrieve(conn, q["question"], v, mode, USERS["executive"], depth) for q, v in zip(questions, vectors)]


def hit(mode: str, i: int, k: int = K, matches=is_passage) -> bool:
    return found(questions[i], results[mode][i].hits[:k], matches)


def score(mode: str, rows, k: int = K, matches=is_passage) -> str:
    n = sum(hit(mode, i, k, matches) for i in rows)
    return f"{n} ({n / len(rows):.0%})"


everything = range(len(questions))
lines = [
    "# Retrieval modes compared",
    "",
    f"{len(questions)} questions, `{EMBEDDING_MODEL}`, exact cosine search, Postgres full text matching any word, "
    f"fused with RRF (k={RRF_K}, {CANDIDATES} candidates from each)."
    + (f" `{HELPER_MODEL}` writes {REWRITES} rewrites and picks the best {PICKED} of {CANDIDATES}." if "rerank" in MODES else ""),
    "",
    f"| Mode | Document in top {K} | " + " | ".join(f"Passage in top {k}" for k in DEPTHS) + " | Median database ms | Median Claude ms |",
    "| --- | --- | " + "--- | " * len(DEPTHS) + "--- | --- |",
]
for mode in MODES:
    cells = [score(mode, everything, matches=is_document), *(score(mode, everything, k) if mode != "rerank" or k <= PICKED else "n/a" for k in DEPTHS)]
    lines.append(f"| {mode} | {' | '.join(cells)} | {median(r.milliseconds for r in results[mode]):.0f} "
                 f"| {median(r.claude_ms for r in results[mode]):.0f} |")

lines += ["", f"## Passage in top {K}, by type", "", f"| Type | Questions | {' | '.join(MODES)} |", "| --- | --- |" + " --- |" * len(MODES)]
for type_ in dict.fromkeys(q["type"] for q in questions):
    rows = [i for i in everything if questions[i]["type"] == type_]
    lines.append(f"| {type_} | {len(rows)} | {' | '.join(score(m, rows) for m in MODES)} |")

pairs = [("hybrid", "vector")] + ([("rerank", "hybrid")] if "rerank" in MODES else [])
for title, winner, loser in [c for a, b in pairs for c in ((f"Fixed by {a}", a, b), (f"Broken by {a}", b, a))]:
    lines += ["", f"## {title}", ""]
    lines += [f"- {q['id']}: {q['question']}" for i, q in enumerate(questions) if hit(winner, i) and not hit(loser, i)]

text = "\n".join(lines) + "\n"
print(text)
(ROOT / f"eval/results/{'v3' if 'rerank' in MODES else 'v2'}-retrieval.md").write_text(text)
