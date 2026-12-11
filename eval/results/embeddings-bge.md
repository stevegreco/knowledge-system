# Retrieval modes compared

36 questions over company and gitlab-docs, `BAAI/bge-small-en-v1.5`, exact cosine search, Postgres full text matching any word, fused with RRF (k=60, 30 candidates from each). `claude-haiku-5-5` writes 2 rewrites and picks the best 10 of 30. Embedding a question took 15 ms (median).

| Mode | Document in top 5 | Passage in top 5 | Passage in top 10 | Passage in top 30 | Median database ms | Median Claude ms |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 29 (81%) | 23 (64%) | 27 (75%) | 31 (86%) | 57 | 0 |
| keyword | 25 (69%) | 18 (50%) | 21 (58%) | 26 (72%) | 76 | 0 |
| hybrid | 31 (86%) | 25 (69%) | 29 (81%) | 31 (86%) | 135 | 0 |
| rewrite | 32 (89%) | 28 (78%) | 32 (89%) | 33 (92%) | 424 | 1313 |
| rerank | 34 (94%) | 34 (94%) | 34 (94%) | n/a | 446 | 2588 |
| rerank-only | 31 (86%) | 30 (83%) | 31 (86%) | n/a | 135 | 1270 |

## Passage in top 5, by type

| Type | Questions | vector | keyword | hybrid | rewrite | rerank | rerank-only |
| --- | --- | --- | --- | --- | --- | --- | --- |
| lookup | 16 | 15 (94%) | 14 (88%) | 15 (94%) | 15 (94%) | 16 (100%) | 16 (100%) |
| paraphrase | 11 | 6 (55%) | 1 (9%) | 4 (36%) | 8 (73%) | 11 (100%) | 8 (73%) |
| exact-term | 4 | 1 (25%) | 1 (25%) | 3 (75%) | 3 (75%) | 3 (75%) | 3 (75%) |
| multi-document | 5 | 1 (20%) | 2 (40%) | 3 (60%) | 2 (40%) | 4 (80%) | 3 (60%) |

## Fixed by hybrid

- q29: What is JiHu?
- q30: What does a 2703(d) order get law enforcement?
- q33: Do I have the same deadline for corporate card receipts as for out-of-pocket expense claims?
- q34: I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need?

## Broken by hybrid

- q20: My grandmother died. Do I need to prove it to get time off?
- q22: If I quit, what happens to the shares I've earned the right to buy?

## Fixed by rerank

- q09: What does each letter in the SAFE framework stand for?
- q19: Is there a cap on vacation days?
- q20: My grandmother died. Do I need to prove it to get time off?
- q21: Can I ease back in part-time after having a baby?
- q22: If I quit, what happens to the shares I've earned the right to buy?
- q23: Can I spend a few months working from a beach in another country?
- q24: I got turned down for a job. When can I try again for the same one?
- q25: Who should do most of the talking when a boss meets with someone on their team?
- q35: How long does someone I refer count as my referral, and when is the bonus offered?

## Broken by rerank


## Passage not in top 5

- vector: q09, q19, q21, q23, q24, q25, q28, q29, q30, q32, q33, q34, q35
- keyword: q02, q09, q17, q18, q19, q20, q21, q22, q24, q25, q26, q27, q28, q29, q31, q32, q34, q35
- hybrid: q09, q19, q20, q21, q22, q23, q24, q25, q28, q32, q35
- rewrite: q09, q19, q23, q25, q28, q32, q33, q35
- rerank: q28, q32
- rerank-only: q19, q24, q25, q28, q32, q34
