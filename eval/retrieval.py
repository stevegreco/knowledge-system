"""Retrieval hit rate on the golden questions. No LLM involved.

Run with: uv run python eval/retrieval.py
          uv run python eval/retrieval.py --save v1-retrieval   # writes eval/results/v1-retrieval.md

Two ways to count a hit in the top 5 chunks:
- document: a chunk from the right document. This is the README's hit rate @5.
- passage: the chunk that holds the answer's evidence quote. Stricter, and closer
  to what matters, because the LLM only sees the chunks.

Multi-document questions, and any marked needs_all, need every source. For the others,
any listed source counts.
"""

import argparse
from collections import defaultdict

from golden import load_questions, squash

from knowledge.config import CHUNK_TOKENS, EMBEDDING_MODEL, OVERLAP_TOKENS, ROOT, USERS
from knowledge.embed import embed_query
from knowledge.db import connect
from knowledge.search import Hit, search

K = 5
DEEP = 50  # how far down to look for the evidence when it missed the top 5


def is_document(hit: Hit, source: dict) -> bool:
    # Another catalog can have the same path. golden.jsonl is all company, so its sources leave the catalog out.
    return (hit.catalog, hit.source_uri) == (source.get("catalog", "company"), source["path"])


def is_passage(hit: Hit, source: dict) -> bool:
    return is_document(hit, source) and squash(source["evidence"]) in squash(hit.text)


def found(question: dict, hits: list[Hit], matches) -> bool:
    need = all if question["type"] == "multi-document" or question.get("needs_all") else any
    return need(any(matches(h, s) for h in hits) for s in question["sources"])


def rank(source: dict, hits: list[Hit]) -> str:
    return next((str(i) for i, h in enumerate(hits, 1) if is_passage(h, source)), f"over {DEEP}")


def report() -> str:
    scores, misses = defaultdict(list), []
    with connect() as conn:
        for q in load_questions():
            if q["type"] == "no-answer":
                continue  # nothing to retrieve; step 5 tests the refusal
            # Always exact, so the v1 baseline stays comparable whatever EXACT_SEARCH says.
            hits = search(conn, embed_query(q["question"]), USERS["executive"], DEEP, exact=True).hits
            document, passage = (found(q, hits[:K], m) for m in (is_document, is_passage))
            for group in (q["type"], "**all**"):
                scores[group].append((document, passage))
            if not passage:
                misses.append((q, document, hits))

    lines = [
        f"# Retrieval hit rate @{K}",
        "",
        f"Exact cosine search, `{EMBEDDING_MODEL}`, chunks of up to {CHUNK_TOKENS} tokens "
        f"with {OVERLAP_TOKENS} overlap.",
        "",
        "| Type | Questions | Document hit | Passage hit |",
        "| --- | --- | --- | --- |",
    ]
    for group in sorted(scores, key=lambda g: g == "**all**"):
        rows = scores[group]
        d, p = (sum(column) for column in zip(*rows))
        lines.append(f"| {group} | {len(rows)} | {d} ({d / len(rows):.0%}) | {p} ({p / len(rows):.0%}) |")
    lines += ["", "## Passage misses", "", "| Question | Type | Right document? | Evidence rank | Top result |", "| --- | --- | --- | --- | --- |"]
    for q, document, hits in misses:
        ranks = ", ".join(rank(s, hits) for s in q["sources"])
        top = hits[0].section_path.replace("|", "/")
        lines.append(f"| {q['id']}: {q['question']} | {q['type']} | {'yes' if document else 'no'} | {ranks} | {top} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--save", metavar="NAME", help="also write eval/results/NAME.md")
    name = args.parse_args().save
    text = report()
    print(text)
    if name:
        path = ROOT / f"eval/results/{name}.md"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
