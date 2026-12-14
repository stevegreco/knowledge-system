"""Graded runs side by side: is a cheaper model good enough?

Run with: uv run python eval/models.py v4-neighbors haiku sonnet    # writes eval/results/models.md

Costs cover the answer only, at the prices in config.py. Searching costs the same for every model.
"""

import sys
from statistics import median

from answers import load
from golden import save_report

from knowledge.config import ROOT
from knowledge.usage import cost

runs = {name: load(ROOT / f"eval/results/{name}.jsonl") for name in sys.argv[1:]}
if not runs or not all(runs.values()) or any(r["correct"] is None for rows in runs.values() for r in rows):
    raise SystemExit("Name at least one run. Every run must exist and be graded.")
if len({frozenset(r["id"] for r in rows) for rows in runs.values()}) > 1:
    raise SystemExit("These runs answered different questions, so they can't be compared.")

lines = ["# Models compared", "", "| Run | Model, effort | Correct | Bad citations | Median s | Cost per answer | Cost per correct answer |", "| --- |" + " --- |" * 6]
for name, rows in runs.items():
    model, effort = rows[0].get("model", "claude-opus-5-5"), rows[0].get("effort", "low")  # what runs used before they stored it
    spent = sum(cost(model, r["input_tokens"], r["output_tokens"]) for r in rows)
    right = sum(r["correct"] for r in rows)
    bad = sum(len(r["unsupported"]) + len(r["invalid_citations"]) for r in rows)
    lines.append(f"| {name} | {model}, {effort} | {right} of {len(rows)} | {bad} | {median(r['seconds'] for r in rows):.1f} "
                 f"| {spent / len(rows) * 100:.2f}¢ | {spent / right * 100:.2f}¢ |" if right else f"| {name} | {model}, {effort} | 0 | {bad} | | | |")

lines += ["", "## Wrong answers", ""]
lines += [f"- {name}, {r['id']}: {r['question']}" for name, rows in runs.items() for r in rows if not r["correct"]]
text = "\n".join(lines) + "\n"
save_report("models", text)
print(text)
