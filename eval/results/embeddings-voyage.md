# Retrieval modes compared

36 questions over company and gitlab-docs, `voyage-4-large`, exact cosine search, Postgres full text matching any word, fused with RRF (k=60, 30 candidates from each). `claude-haiku-5-5` writes 2 rewrites and picks the best 10 of 30. Embedding a question took 220 ms (median).

| Mode | Document in top 5 | Passage in top 5 | Passage in top 10 | Passage in top 30 | Median database ms | Median Claude ms |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 32 (89%) | 28 (78%) | 31 (86%) | 35 (97%) | 139 | 0 |
| keyword | 25 (69%) | 18 (50%) | 21 (58%) | 26 (72%) | 82 | 0 |
| hybrid | 32 (89%) | 28 (78%) | 32 (89%) | 35 (97%) | 212 | 0 |
| rewrite | 33 (92%) | 30 (83%) | 34 (94%) | 34 (94%) | 733 | 1326 |
| rerank | 33 (92%) | 33 (92%) | 34 (94%) | n/a | 734 | 2599 |
| rerank-only | 34 (94%) | 34 (94%) | 34 (94%) | n/a | 212 | 1252 |

## Passage in top 5, by type

| Type | Questions | vector | keyword | hybrid | rewrite | rerank | rerank-only |
| --- | --- | --- | --- | --- | --- | --- | --- |
| lookup | 16 | 15 (94%) | 14 (88%) | 15 (94%) | 15 (94%) | 16 (100%) | 16 (100%) |
| paraphrase | 11 | 9 (82%) | 1 (9%) | 8 (73%) | 10 (91%) | 11 (100%) | 11 (100%) |
| exact-term | 4 | 2 (50%) | 1 (25%) | 2 (50%) | 3 (75%) | 3 (75%) | 3 (75%) |
| multi-document | 5 | 2 (40%) | 2 (40%) | 3 (60%) | 2 (40%) | 3 (60%) | 4 (80%) |

## Fixed by hybrid

- q23: Can I spend a few months working from a beach in another country?
- q33: Do I have the same deadline for corporate card receipts as for out-of-pocket expense claims?

## Broken by hybrid

- q21: Can I ease back in part-time after having a baby?
- q22: If I quit, what happens to the shares I've earned the right to buy?

## Fixed by rerank

- q09: What does each letter in the SAFE framework stand for?
- q19: Is there a cap on vacation days?
- q21: Can I ease back in part-time after having a baby?
- q22: If I quit, what happens to the shares I've earned the right to buy?
- q29: What is JiHu?
- q35: How long does someone I refer count as my referral, and when is the bonus offered?

## Broken by rerank

- q34: I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need?

## Passage not in top 5

- vector: q09, q19, q23, q28, q29, q32, q33, q35
- keyword: q02, q09, q17, q18, q19, q20, q21, q22, q24, q25, q26, q27, q28, q29, q31, q32, q34, q35
- hybrid: q09, q19, q21, q22, q28, q29, q32, q35
- rewrite: q09, q19, q28, q32, q35, q36
- rerank: q28, q32, q34
- rerank-only: q28, q32
