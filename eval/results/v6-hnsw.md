# Exact search or HNSW for retrieval

Until now every mode searched vectors exactly: compare the question with all 24,000 chunks, about 57 ms.
This measures whether the HNSW index can take over without losing hits. Measured December 2026, `BAAI/bge-small-en-v1.5`.

## Recall of the index alone

`scripts/compare_hnsw.py`: the share of the true top 10 (from exact search) that HNSW also finds, 41 golden questions.

| Setting | Recall@10 | Median ms | Perfect |
| --- | --- | --- | --- |
| exact | 1.000 | 58.0 | 41 |
| ef_search=40 | 0.922 | 1.5 | 32 |
| ef_search=100 | 0.978 | 2.1 | 36 |
| ef_search=200 | 0.995 | 3.1 | 40 |

## What it does to retrieval

`eval/compare.py`, free modes, 36 questions over company and gitlab-docs. Passage hits at 5, 10, and 30.

| Setting | Mode | Document @5 | Passage @5 | @10 | @30 | Median database ms |
| --- | --- | --- | --- | --- | --- | --- |
| exact | vector | 29 (81%) | 23 (64%) | 27 (75%) | 31 (86%) | 57 |
| exact | hybrid | 31 (86%) | 25 (69%) | 29 (81%) | 31 (86%) | 130 |
| ef_search=40 | vector | 27 (75%) | 21 (58%) | 25 (69%) | 29 (81%) | 2 |
| ef_search=40 | hybrid | 31 (86%) | 25 (69%) | 29 (81%) | 31 (86%) | 74 |
| ef_search=100 | vector | 29 (81%) | 23 (64%) | 27 (75%) | 31 (86%) | 3 |
| ef_search=100 | hybrid | 31 (86%) | 25 (69%) | 29 (81%) | 31 (86%) | 77 |
| ef_search=200 | vector | 29 (81%) | 23 (64%) | 27 (75%) | 31 (86%) | 3 |
| ef_search=200 | hybrid | 31 (86%) | 25 (69%) | 29 (81%) | 31 (86%) | 77 |

`eval/snapshot.py check --loose`, every golden and OKF question, as employee and as executive, all three free modes:
208 of 348 passage hits @5 before and after. 33 rankings changed below the hits. Leakage stayed at zero.

## Decision

`EXACT_SEARCH = False` and `EF_SEARCH = 100` in config.py. At 100, HNSW finds the same passages as exact search,
and hybrid search takes 70 to 77 ms instead of 125 to 130. Hybrid fusion hides most of what ef_search=40 loses in vector
mode alone, but 100 costs only a millisecond more.

Keyword search (about 70 ms) is now the slow half of hybrid search. `ts_rank` reads every matching chunk to rank them,
and a question of ordinary words matches most of the corpus with `|`.

The vector search lab in the UI still defaults to exact, so it can show what HNSW misses.
