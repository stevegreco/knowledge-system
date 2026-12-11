"""Compare HNSW with exact search: how much recall does the speed cost?

Run with: uv run python scripts/compare_hnsw.py
Uses the golden questions as queries. Recall@10 is the share of the true 10
nearest chunks (from exact search) that HNSW also found.
"""

import json
from statistics import mean, median

from knowledge.catalogs import ALL_CATALOGS
from knowledge.config import ROOT, USERS
from knowledge.embed import embed_query
from knowledge.db import connect
from knowledge.search import METRICS, SEARCH_SQL, configure, search

K = 10
REPEATS = 5
EF_VALUES = [10, 20, 40, 100, 200]
GROUPS = USERS["executive"]  # try "employee" to see HNSW with a filter that removes chunks

questions = [json.loads(line)["question"] for line in (ROOT / "eval/golden.jsonl").open()]
vectors = [embed_query(q) for q in questions]


def run(conn, **options):
    """Chunk ids per question, the median time, and how many queries used the index."""
    results = [[search(conn, v, GROUPS, K, **options) for v in vectors] for _ in range(REPEATS)]
    ids = [{h.chunk_id for h in r.hits} for r in results[0]]
    times = [r.milliseconds for round_ in results[1:] for r in round_]  # round 0 warms the cache
    return ids, median(times), sum(r.used_index for r in results[0])


with connect() as conn:
    truth, exact_ms, _ = run(conn, exact=True)
    print(f"{len(vectors)} questions, top {K}\n")
    print(f"{'':16}{'recall@10':>10}{'median ms':>11}{'perfect':>9}{'used index':>12}")
    print(f"{'exact':16}{1:>10.3f}{exact_ms:>11.2f}{len(vectors):>9}{0:>12}")
    for ef in EF_VALUES:
        found, ms, indexed = run(conn, exact=False, ef_search=ef)
        recalls = [len(f & t) / K for f, t in zip(found, truth)]
        print(f"{f'ef_search={ef}':16}{mean(recalls):>10.3f}{ms:>11.2f}{recalls.count(1):>9}{indexed:>12}")
        if ef == 40:
            worst = min(range(len(recalls)), key=recalls.__getitem__)
            note = f"Lowest recall at ef_search=40: {recalls[worst]:.1f} for {questions[worst]!r}"
    print(f"\n{note}")

    orders = {m: [[h.chunk_id for h in search(conn, v, GROUPS, K, m, exact=True).hits] for v in vectors] for m in METRICS}
    same = sum(a == b == c for a, b, c in zip(*orders.values()))
    print(f"Same top {K} in the same order for cosine, L2, and inner product: {same} of {len(vectors)}")

    for name, exact in (("exact", True), ("HNSW", False)):
        with conn.transaction():
            configure(conn, exact, 40)
            sql = "EXPLAIN (ANALYZE, COSTS OFF) " + SEARCH_SQL.format(op="<=>")
            print(f"\n--- {name} plan")
            for (line,) in conn.execute(sql, {"vector": vectors[0], "groups": GROUPS, "catalogs": ALL_CATALOGS, "k": K}):
                print(line if len(line) < 120 else line[:100] + " ...")
