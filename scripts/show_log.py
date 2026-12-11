"""Read the query log.

Run with: uv run python scripts/show_log.py        # the latest questions, without the evals
          uv run python scripts/show_log.py 123    # everything behind question 123
"""

import sys

from psycopg.rows import dict_row

from knowledge.search import connect

with connect() as conn:
    conn.row_factory = dict_row
    if len(sys.argv) == 1:
        for r in conn.execute("SELECT * FROM query_log WHERE caller <> 'eval' ORDER BY id DESC LIMIT 20"):
            kind = "search" if r["answered"] is None else "answered" if r["answered"] else "no answer"
            print(f"{r['id']:>6}  {r['asked_at']:%b %d %H:%M}  {r['username']:15} {r['caller']:4} "
                  f"{'ERROR' if r['error'] else kind:10} ${r['cost_usd']:.4f}  {r['question']}")  # fmt: skip
        sys.exit()

    r = conn.execute("SELECT * FROM query_log WHERE id = %s", (int(sys.argv[1]),)).fetchone()
    if not r:
        sys.exit("No such question in the log.")
    print(f"{r['question']}\n\nAsked by {r['username']} through {r['caller']}, {r['asked_at']:%Y-%m-%d %H:%M}, {r['mode']} search in {', '.join(r['catalogs'])}")
    print(f"Search {r['search_ms'] or 0:.0f} ms, answer {r['answer_ms'] or 0:.0f} ms, ${r['cost_usd']:.4f}")
    for c in conn.execute("SELECT * FROM llm_calls WHERE trace = %s ORDER BY id", (r["trace"],)):
        print(f"  {c['purpose']:8} {c['model']}: {c['input_tokens']:,} tokens in, {c['output_tokens']:,} out, "
              f"{c['milliseconds'] / 1000:.1f} s, ${c['cost_usd']:.4f}")  # fmt: skip
    if r["rewrites"]:
        print("Also searched for: " + "; ".join(r["rewrites"]))
    print(f"\n{r['error'] or r['answer'] or '(search only)'}\n\nChunks, in the order Claude saw them (* = cited):")
    for n, chunk_id in enumerate(r["chunk_ids"], 1):
        c = conn.execute(
            "SELECT c.section_path, c.access_groups, d.source_uri FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id = %s",
            (chunk_id,),
        ).fetchone()
        what = f"{c['section_path']}  {c['access_groups']}\n          {c['source_uri']}" if c else "replaced by a later ingest"
        print(f"{'*' if n in r['citations'] else ' '} [{n}] {chunk_id}  {what}")
