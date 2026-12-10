"""What Claude costs, from the llm_calls table. The web UI shows the same at /usage.html.

Run with: uv run python scripts/usage.py            # this month
          uv run python scripts/usage.py 2026-12    # another month
"""

import sys

from knowledge.search import connect
from knowledge.usage import report


def table(title: str, headers: list[str], rows: list[list]) -> None:
    cells = [headers, *([f"{v:,}" if isinstance(v, int) else str(v) for v in row] for row in rows)]
    widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]
    print(f"\n{title}")
    for row in cells:
        print("  " + "  ".join(c.ljust(w) if i == 0 else c.rjust(w) for i, (c, w) in enumerate(zip(row, widths))))


with connect() as conn:
    r = report(conn, *sys.argv[1:2])
if not r["calls"]:
    sys.exit(f"No calls to Claude recorded in {r['month']}.")

print(f"{r['month']}: ${r['cost']:.2f} of the ${r['budget']} budget, {r['calls']:,} calls, {r['incomplete']} without a complete reply.")
table("By day (UTC) and model", ["Day, model", "Calls", "Tokens in", "Tokens out", "Cost"], [
    [f"{d['day']:%b %d}  {d['model']}", d["calls"], d["input_tokens"], d["output_tokens"], f"${d['cost']:.4f}"] for d in r["by_day"]])
table("By job, per call", ["Job, model, effort", "Calls", "Tokens in", "Tokens out", "Thinking", "Median s", "Cost"], [
    [f"{j['purpose']}  {j['model']}  {j['effort']}", j["calls"], j["input_tokens"], j["output_tokens"], j["thinking_tokens"],
     f"{j['seconds']:.1f}", f"${j['cost']:.5f}"] for j in r["by_job"]])
table("By who asked", ["Caller", "Calls", "Cost"], [
    [f"{c['caller']}  {c['run'] or ''}", c["calls"], f"${c['cost']:.4f}"] for c in r["by_caller"]])
