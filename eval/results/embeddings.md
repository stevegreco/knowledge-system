# Local vs. hosted embeddings

`BAAI/bge-small-en-v1.5` (local, 384 dimensions) against `voyage-4-large` (Voyage through MongoDB Atlas, 1024 dimensions), December 10, 2026. Same 23,343 chunks in both databases, checked text for text. 36 golden questions over `company` and `gitlab-docs`. Full reports: [embeddings-bge.md](embeddings-bge.md) and [embeddings-voyage.md](embeddings-voyage.md).

## Passage in top 5, of 36

| Mode | bge-small | voyage-4-large | Change |
| --- | --- | --- | --- |
| vector | 23 | 28 | +5 |
| keyword | 18 | 18 | same, no embeddings |
| hybrid | 25 | 28 | +3 |
| rewrite | 28 to 30 | 30 | about the same |
| rewrite + rerank (the app's answer mode) | 32 to 34 | 33 | about the same |
| rerank only, no rewriting | 30 to 31 | 34 | +3 or more |
| Passage in top 30, hybrid (the reranker's ceiling) | 31 | 35 | +4 |

The modes that use Claude moved by up to two questions between runs with nothing changed, so the bge ranges come from repeated runs (three, or two for rerank only). Voyage had one run. Differences of one or two there are noise.

## Speed and cost

| | bge-small | voyage-4-large |
| --- | --- | --- |
| Embedding a question, median | 15 ms | 220 ms (a network call) |
| Vector search in Postgres, exact, median | 57 ms | 139 ms (vectors 2.7 times longer) |
| Question to reranked results, median | about 3.0 s with rewriting | about 1.7 s without it |
| Loading the corpus | free, minutes | 4.1 million tokens, 16 minutes; free within the first 200 million, $0.50 at list price |
| Cost per question | nothing | about $0.000002 |

## Against the bar set before the run

- **Hybrid at 29 or more: missed by one.** It went from 25 to 28. Most of the gain is on paraphrased questions (4 to 8 of 11).
- **Rerank without rewriting matches today's answer mode: met, from one run.** 34, against 32 to 34 for the current mode. Rewriting stops adding anything, because better embeddings already put the passages on the short list: 35 of 36 are in the top 30, against 31.

## What it means

- Better embeddings help the first-stage search most, and that makes rewriting unnecessary. Dropping it would cut about 1.3 seconds and one Claude call per question.
- The answer mode, which already rewrites and reranks, gets no more accurate.
- The local model stays the default for now. Before switching, repeat the Voyage run to confirm the rerank-only result, and weigh sending every chunk and question to an outside service.
- For an enterprise, the result on GitLab's public documents may not carry over. The method does: load the same chunks into a second database and run `eval/compare.py --claude --save NAME` against each.
