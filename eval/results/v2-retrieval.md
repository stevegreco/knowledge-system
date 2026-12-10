# Retrieval modes compared

36 questions, `BAAI/bge-small-en-v1.5`, exact cosine search, Postgres full text matching any word, fused with RRF (k=60, 30 candidates from each).

| Mode | Document in top 5 | Passage in top 5 | Passage in top 10 | Passage in top 30 | Median database ms | Median Claude ms |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 31 (86%) | 24 (67%) | 28 (78%) | 32 (89%) | 19 | 0 |
| keyword | 25 (69%) | 18 (50%) | 22 (61%) | 26 (72%) | 33 | 0 |
| hybrid | 31 (86%) | 25 (69%) | 30 (83%) | 33 (92%) | 51 | 0 |

## Passage in top 5, by type

| Type | Questions | vector | keyword | hybrid |
| --- | --- | --- | --- | --- |
| lookup | 16 | 15 (94%) | 14 (88%) | 15 (94%) |
| paraphrase | 11 | 7 (64%) | 1 (9%) | 4 (36%) |
| exact-term | 4 | 1 (25%) | 1 (25%) | 3 (75%) |
| multi-document | 5 | 1 (20%) | 2 (40%) | 3 (60%) |

## Fixed by hybrid

- q29: What is JiHu?
- q30: What does a 2703(d) order get law enforcement?
- q33: Do I have the same deadline for corporate card receipts as for out-of-pocket expense claims?
- q34: I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need?

## Broken by hybrid

- q20: My grandmother died. Do I need to prove it to get time off?
- q22: If I quit, what happens to the shares I've earned the right to buy?
- q24: I got turned down for a job. When can I try again for the same one?
