"""Answer quality on the golden questions, graded by you.

1. uv run python eval/answers.py run v1-baseline      # asks Claude every question (costs money)
2. uv run python eval/answers.py grade v1-baseline    # you mark each answer; stop and resume any time
3. uv run python eval/answers.py report v1-baseline   # writes eval/results/v1-baseline.md

To compare models, let another one answer from the chunks of an earlier run. Nothing is searched
again, so only the model differs. Then grade it and run eval/models.py:
   uv run python eval/answers.py run haiku --model claude-haiku-5-5 --chunks-from v4-neighbors

Grades can also be drafted by a model. Those rows have a "draft" with its reason, and step 2
then shows only the close calls, for you to confirm or change.

Answers and grades are kept in eval/results/NAME.jsonl. Running step 1 again only
asks the questions that are missing from it.
"""

import argparse
import json
import time
from pathlib import Path

from golden import load_questions
from retrieval import found, is_document, is_passage

from knowledge.answer import answer
from knowledge.claude import AnswerError
from knowledge.config import ANSWER_EFFORT, ANSWER_MODE, CLAUDE_MODEL, EMBEDDING_MODEL, NEIGHBORS, PRICES, ROOT, TOP_K, USERS
from knowledge.embed import embed_query
from knowledge.retrieve import retrieve
from knowledge.search import Hit, connect, neighbors
from knowledge.usage import track


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open()] if path.exists() else []


def save(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def load_chunks(conn, ids: list[int]) -> list[Hit]:
    rows = conn.execute(
        """SELECT c.id, 0, c.catalog, d.source_uri, d.title, d.doc_type, c.section_path, c.text, (c.metadata->>'legacy')::boolean, c.access_groups
           FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id = ANY(%s)""",
        (ids,),
    )
    hits = {row[0]: Hit(*row) for row in rows}
    if len(hits) < len(ids):
        raise SystemExit("Some of that run's chunks were replaced by a later ingest. Make a new run to copy from.")
    return [hits[i] for i in ids]


def run(path: Path, model: str, effort: str, chunks_from: str | None) -> None:
    path.parent.mkdir(exist_ok=True)
    rows = load(path)
    done = {row["id"] for row in rows}
    saved = {row["id"]: row["chunk_ids"] for row in load(path.with_name(f"{chunks_from}.jsonl"))} if chunks_from else {}
    if chunks_from and not saved:
        raise SystemExit(f"There is no run called {chunks_from}.")
    source = f"the chunks of {chunks_from}" if chunks_from else f"top {TOP_K} by {ANSWER_MODE} search, {NEIGHBORS} neighbor(s) on each side"
    with connect() as conn:
        for q in load_questions():
            if q["id"] in done:
                continue
            with track("eval", path.stem):
                if saved:
                    hits = load_chunks(conn, saved[q["id"]])
                else:
                    vector, groups = embed_query(q["question"]), USERS["executive"]
                    hits = retrieve(conn, q["question"], vector, ANSWER_MODE, groups, TOP_K).hits
                    hits += neighbors(conn, vector, groups, hits)
                started = time.perf_counter()
                result = answer(q["question"], hits, model=model, effort=effort)
            has_sources = q["type"] != "no-answer"
            rows.append({
                "id": q["id"],
                "type": q["type"],
                "question": q["question"],
                "expected": q["expected_answer"],
                "settings": f"{model} at {effort} effort, {source}, {EMBEDDING_MODEL}",
                "model": model,
                "effort": effort,
                "document": found(q, hits, is_document) if has_sources else None,
                "passage": found(q, hits, is_passage) if has_sources else None,
                "answered": result.answered,
                "answer": result.text,
                "chunk_ids": [h.chunk_id for h in hits],
                "neighbors": sum(h.neighbor for h in hits),
                "cited": {n: f"{hits[n - 1].section_path}\n{hits[n - 1].text}" for n in result.citations},
                "invalid_citations": result.invalid_citations,
                "input_tokens": result.input_tokens,
                "output_tokens": result.output_tokens,
                "seconds": round(time.perf_counter() - started, 1),
                "correct": None,  # your grade
                "unsupported": None,  # cited sources that don't back up the answer
            })
            save(path, rows)  # after every answer, so a failure never loses paid work
            print(f"{q['id']} {'answered' if result.answered else 'refused '}  {q['question']}")


def needs_grading(row: dict) -> bool:
    open_call = row.get("draft", {}).get("close_call") and not row.get("reviewed")
    return row["correct"] is None or bool(open_call)


def grade(path: Path) -> None:
    rows = load(path)
    for i, row in enumerate(rows, 1):
        if not needs_grading(row):
            continue
        print(f"\n{'=' * 80}\n{i} of {len(rows)} · {row['type']}\n\nQUESTION  {row['question']}")
        print(f"\nEXPECTED  {row['expected']}\n\nANSWER    {row['answer']}")
        for n, text in row["cited"].items():
            print(f"\n--- [{n}] {text}")
        if draft := row.get("draft"):
            print(f"\nDRAFT     {'correct' if row['correct'] else 'wrong'}: {draft['reason']}")
        while (reply := input("\nCorrect? (y/n, q to stop) ").strip().lower()) not in ("y", "n", "q"):
            pass
        if reply == "q":
            return
        unsupported = []
        if row["cited"]:
            typed = input(f"Cited sources that DON'T support the answer, from {', '.join(row['cited'])} (Enter for none): ")
            unsupported = [n for n in row["cited"] if n in typed.replace(",", " ").split()]
        row["correct"], row["unsupported"], row["reviewed"] = reply == "y", unsupported, True
        save(path, rows)
    print("\nAll graded. Next: the report command.")


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "none"


def report(path: Path) -> str:
    rows = load(path)
    ungraded = sum(row["correct"] is None for row in rows)
    missing = len(load_questions()) - len(rows)
    if ungraded or missing:
        raise SystemExit(f"Not ready: {missing} questions not asked, {ungraded} answers not graded.")

    answerable = [r for r in rows if r["type"] != "no-answer"]
    no_answer = [r for r in rows if r["type"] == "no-answer"]
    cited = sum(len(r["cited"]) + len(r["invalid_citations"]) for r in rows)
    bad = sum(len(r["unsupported"]) + len(r["invalid_citations"]) for r in rows)
    count = lambda group, key: sum(bool(r.get(key)) for r in group)

    lines = [f"# {path.stem}", "", *sorted({r["settings"] + "." for r in rows}), ""]
    if drafted := [r for r in rows if "draft" in r]:
        reviewed, still_open = count(drafted, "reviewed"), sum(needs_grading(r) for r in rows)
        lines += [f"**Grades drafted by {drafted[0]['draft']['by']}.** A person has reviewed {reviewed} of {len(drafted)}; "
                  f"{still_open} close calls are still open.", ""]
    lines += ["| Measure | Score |", "| --- | --- |"]
    lines += [f"| Right document retrieved | {share(count(answerable, 'document'), len(answerable))} |"]
    lines += [f"| Right passage retrieved | {share(count(answerable, 'passage'), len(answerable))} |"]
    lines += [f"| Correct answers, all questions | {share(count(rows, 'correct'), len(rows))} |"]
    lines += [f"| Refused when there is no answer | {share(sum(not r['answered'] for r in no_answer), len(no_answer))} |"]
    lines += [f"| Citations that support the answer | {share(cited - bad, cited)} |"]
    lines += [f"| Median seconds for Claude | {sorted(r['seconds'] for r in rows)[len(rows) // 2]} |"]
    lines += [f"| Tokens in / out | {sum(r['input_tokens'] for r in rows):,} / {sum(r['output_tokens'] for r in rows):,} |"]

    lines += ["", "## By question type", "", "| Type | Right passage | Correct answer |", "| --- | --- | --- |"]
    for kind in dict.fromkeys(r["type"] for r in rows):
        group = [r for r in rows if r["type"] == kind]
        passage = "n/a" if kind == "no-answer" else share(count(group, "passage"), len(group))
        lines.append(f"| {kind} | {passage} | {share(count(group, 'correct'), len(group))} |")

    lines += ["", "## Which half to blame", "", "Questions that have an answer in the corpus.", ""]
    lines += ["| | Correct | Wrong or refused |", "| --- | --- | --- |"]
    for label, hit in (("Passage retrieved", True), ("Passage missed", False)):
        group = [r for r in answerable if r["passage"] is hit]
        right = count(group, "correct")
        lines.append(f"| {label} | {right} | {len(group) - right} |")
    lines += ["", "Wrong with the passage retrieved points to generation. Wrong with it missed points to retrieval."]

    lines += ["", "## Wrong answers", ""]
    for r in rows:
        if not r["correct"]:
            cause = "" if r["passage"] is None else ", passage retrieved" if r["passage"] else ", passage missed"
            lines += [f"- **{r['id']}: {r['question']}** ({r['type']}{cause})", f"  - Expected: {r['expected']}"]
            lines += [f"  - Got: {' '.join(r['answer'].split())}"]
            if "draft" in r and not r.get("reviewed"):
                lines += [f"  - Draft reason: {r['draft']['reason']}"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["run", "grade", "report"])
    parser.add_argument("name")
    parser.add_argument("--model", choices=[m for m in PRICES if m.startswith("claude-")], default=CLAUDE_MODEL)
    parser.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"], default=ANSWER_EFFORT)
    parser.add_argument("--chunks-from", metavar="RUN")
    args = parser.parse_args()
    path = ROOT / f"eval/results/{args.name}.jsonl"
    if args.command == "run":
        try:
            run(path, args.model, args.effort, args.chunks_from)
        except AnswerError as error:
            raise SystemExit(f"{error} Run the same command again to continue.")
    elif args.command == "grade":
        grade(path)
    else:
        text = report(path)
        path.with_suffix(".md").write_text(text)
        print(text)
