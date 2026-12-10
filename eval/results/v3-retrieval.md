# Retrieval modes compared

36 questions, `BAAI/bge-small-en-v1.5`, exact cosine search, Postgres full text matching any word, fused with RRF (k=60, 30 candidates from each). `claude-haiku-5-5` writes 2 rewrites and picks the best 10 of 30.

| Mode | Document in top 5 | Passage in top 5 | Passage in top 10 | Passage in top 30 | Median database ms | Median Claude ms |
| --- | --- | --- | --- | --- | --- | --- |
| vector | 31 (86%) | 24 (67%) | 28 (78%) | 32 (89%) | 17 | 0 |
| keyword | 25 (69%) | 18 (50%) | 22 (61%) | 26 (72%) | 30 | 0 |
| hybrid | 31 (86%) | 25 (69%) | 30 (83%) | 33 (92%) | 47 | 0 |
| rewrite | 32 (89%) | 30 (83%) | 32 (89%) | 34 (94%) | 157 | 1000 |
| rerank | 33 (92%) | 33 (92%) | 34 (94%) | n/a | 160 | 2349 |

## Passage in top 5, by type

| Type | Questions | vector | keyword | hybrid | rewrite | rerank |
| --- | --- | --- | --- | --- | --- | --- |
| lookup | 16 | 15 (94%) | 14 (88%) | 15 (94%) | 15 (94%) | 16 (100%) |
| paraphrase | 11 | 7 (64%) | 1 (9%) | 4 (36%) | 10 (91%) | 11 (100%) |
| exact-term | 4 | 1 (25%) | 1 (25%) | 3 (75%) | 3 (75%) | 3 (75%) |
| multi-document | 5 | 1 (20%) | 2 (40%) | 3 (60%) | 2 (40%) | 3 (60%) |

## Fixed by hybrid

- q29: What is JiHu?
- q30: What does a 2703(d) order get law enforcement?
- q33: Do I have the same deadline for corporate card receipts as for out-of-pocket expense claims?
- q34: I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need?

## Broken by hybrid

- q20: My grandmother died. Do I need to prove it to get time off?
- q22: If I quit, what happens to the shares I've earned the right to buy?
- q24: I got turned down for a job. When can I try again for the same one?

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

- q34: I want to buy a $30,000 tool. Can I expense it, and how many vendor bids do I need?
