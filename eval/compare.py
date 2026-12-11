"""The retrieval modes side by side on the golden questions.

Run with: uv run python eval/compare.py            # the free modes; writes eval/results/v2-retrieval.md
          uv run python eval/compare.py --claude   # adds rewrite and rerank, about 11 cents and 4 minutes;
                                                   # writes eval/results/v3-retrieval.md
          add --save NAME to write eval/results/NAME.md instead, for example to compare embedding models

A hit means the passage with the evidence is in the top k (see retrieval.py).
The top 30 column is the ceiling for a reranker: it can only reorder what the search found.
rerank-only is hybrid search and then the reranker, without rewriting. The app has no such mode: it's here to show
whether rewriting is still worth its time.
"""

import argparse
import time
from statistics import median

from golden import load_questions
from retrieval import K, found, is_document, is_passage

from knowledge.config import CANDIDATES, EF_SEARCH, EMBEDDING_MODEL, EXACT_SEARCH, HELPER_MODEL, REWRITES, ROOT, RRF_K, USERS
from knowledge.embed import embed_query
from knowledge.rerank import rerank
from knowledge.retrieve import CLAUDE_MODES, FREE_MODES, retrieve
from knowledge.db import connect
from knowledge.search import SearchResult
from knowledge.usage import track

DEPTHS = (K, 10, CANDIDATES)
PICKED = 10  # how many the reranker picks, so it has no top 30
# The catalogs the golden questions were written for. Other catalogs would change the results whenever one is added.
CATALOGS = ["company", "gitlab-docs"]
parser = argparse.ArgumentParser()
parser.add_argument("--claude", action="store_true", help="also test rewrite and rerank, which cost money")
parser.add_argument("--save", metavar="NAME", help="write eval/results/NAME.md")
args = parser.parse_args()
MODES = FREE_MODES + ((*CLAUDE_MODES, "rerank-only") if args.claude else ())

questions = [q for q in load_questions() if q["type"] != "no-answer"]
vectors, embed_ms, results = [], [], {}
with connect() as conn, track("eval", args.save or "compare"):
    for q in questions:
        started = time.perf_counter()
        vectors.append(embed_query(q["question"]))
        embed_ms.append((time.perf_counter() - started) * 1000)
    for mode in MODES:
        if mode == "rerank-only":
            results[mode] = []
            for q, r in zip(questions, results["hybrid"]):
                started = time.perf_counter()
                hits = rerank(q["question"], r.hits, PICKED, catalogs=CATALOGS)
                results[mode].append(SearchResult(hits, False, r.milliseconds, claude_ms=(time.perf_counter() - started) * 1000))
            continue
        depth = PICKED if mode == "rerank" else CANDIDATES
        for _ in range(2 if mode in FREE_MODES else 1):  # the first round warms the cache
            results[mode] = [retrieve(conn, q["question"], v, mode, USERS["executive"], depth, catalogs=CATALOGS) for q, v in zip(questions, vectors)]


def hit(mode: str, i: int, k: int = K, matches=is_passage) -> bool:
    return found(questions[i], results[mode][i].hits[:k], matches)


def score(mode: str, rows, k: int = K, matches=is_passage) -> str:
    n = sum(hit(mode, i, k, matches) for i in rows)
    return f"{n} ({n / len(rows):.0%})"


everything = range(len(questions))
lines = [
    "# Retrieval modes compared",
    "",
    f"{len(questions)} questions over {' and '.join(CATALOGS)}, `{EMBEDDING_MODEL}`, {'exact' if EXACT_SEARCH else f'HNSW (ef_search={EF_SEARCH})'} cosine search, Postgres full text matching any word, "
    f"fused with RRF (k={RRF_K}, {CANDIDATES} candidates from each)."
    + (f" `{HELPER_MODEL}` writes {REWRITES} rewrites and picks the best {PICKED} of {CANDIDATES}." if "rerank" in MODES else "")
    + f" Embedding a question took {median(embed_ms):.0f} ms (median).",
    "",
    f"| Mode | Document in top {K} | " + " | ".join(f"Passage in top {k}" for k in DEPTHS) + " | Median database ms | Median Claude ms |",
    "| --- | --- | " + "--- | " * len(DEPTHS) + "--- | --- |",
]
for mode in MODES:
    cells = [score(mode, everything, matches=is_document), *(score(mode, everything, k) if not mode.startswith("rerank") or k <= PICKED else "n/a" for k in DEPTHS)]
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

lines += ["", f"## Passage not in top {K}", ""]
lines += [f"- {mode}: {', '.join(questions[i]['id'] for i in everything if not hit(mode, i))}" for mode in MODES]

text = "\n".join(lines) + "\n"
print(text)
(ROOT / f"eval/results/{args.save or ('v3-retrieval' if args.claude else 'v2-retrieval')}.md").write_text(text)
