"""Does searching every catalog hurt? The free retrieval modes, each question searched two ways.

Run with: uv run python eval/catalogs.py --save v5-catalogs   # writes eval/results/v5-catalogs.md

- right: only the catalogs the question's sources are in. The best routing could do.
- all: every catalog, the default for people and agents.

A drop from right to all means another catalog pushed the answer out of the top 5.
"Wrong catalog in top 5" counts the chunks from catalogs the question isn't about, when searching all:
they are what the reranker and Claude have to see past. Searching only a wrong catalog would find
no answer by definition, so for retrieval it says nothing. The no-answer questions test that for answers.

Both question sets run: golden.jsonl (company) and golden-okf.jsonl (the bundles). No Claude, no cost.
"""

import argparse

from golden import load_questions
from retrieval import K, found, is_passage

from knowledge.catalogs import ALL_CATALOGS
from knowledge.config import ROOT, USERS
from knowledge.embed import embed_query
from knowledge.retrieve import FREE_MODES, retrieve
from knowledge.db import connect

SETS = {"company": "golden.jsonl", "OKF bundles": "golden-okf.jsonl"}


def catalogs_of(question: dict) -> list[str]:
    return sorted({s.get("catalog", "company") for s in question["sources"]})


def run(conn, questions: list[dict], mode: str) -> dict:
    counts = dict(right=0, all=0, top1=0, wrong=0, misses=[])
    for q in questions:
        vector = embed_query(q["question"])
        right = catalogs_of(q)
        in_right = retrieve(conn, q["question"], vector, mode, USERS["executive"], K, catalogs=right).hits
        in_all = retrieve(conn, q["question"], vector, mode, USERS["executive"], K, catalogs=ALL_CATALOGS).hits
        counts["right"] += found(q, in_right, is_passage)
        counts["all"] += found(q, in_all, is_passage)
        counts["top1"] += bool(in_all) and in_all[0].catalog in right
        counts["wrong"] += sum(h.catalog not in right for h in in_all)
        if found(q, in_right, is_passage) and not found(q, in_all, is_passage):
            counts["misses"].append((q, sorted({h.catalog for h in in_all if h.catalog not in right})))
    return counts


def report() -> str:
    lines = [
        "# Searching the right catalogs vs. all of them",
        "",
        f"{len(ALL_CATALOGS)} catalogs. Passage hit in the top {K}, as the executive (who may see everything).",
        "",
        f"| Questions | Mode | Right catalogs | All catalogs | Top result in a right catalog | Wrong catalog in top {K} |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lost = []
    with connect() as conn:
        for name, file in SETS.items():
            # Linked questions need an agent to follow links from where search lands, so search alone isn't their test.
            questions = [q for q in load_questions(file) if q["type"] not in ("no-answer", "linked")]
            n = len(questions)
            pct = lambda x: f"{x} ({x / n:.0%})"  # noqa: E731
            for mode in FREE_MODES:
                c = run(conn, questions, mode)
                lines.append(f"| {name} ({n}) | {mode} | {pct(c['right'])} | {pct(c['all'])} | {pct(c['top1'])} "
                             f"| {c['wrong']} of {n * K} ({c['wrong'] / (n * K):.0%}) |")
                lost += [(name, mode, q, crowd) for q, crowd in c["misses"]]

    lines += ["", "## Found in the right catalogs, lost when searching all", ""]
    # With no other catalog in the top 5, hybrid fusion reordered the right ones: other catalogs took candidate slots.
    lines += [f"- {name}, {mode}: {q['id']} {q['question']} Pushed out by: {', '.join(crowd) or 'no other catalog in the top 5'}"
              for name, mode, q, crowd in lost]
    lines += [] if lost else ["None."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--save", metavar="NAME", help="also write eval/results/NAME.md")
    name = args.parse_args().save
    text = report()
    print(text)
    if name:
        (ROOT / f"eval/results/{name}.md").write_text(text)
