# Tracing a bad answer

**Question:** Can I spend a few months working from a beach in another country?

**What was wrong:** the answer said yes, up to 183 days, and only suggested talking to your manager. The handbook says manager approval is required "regardless of the length of time".

Found with `uv run python scripts/show_log.py ID`, then by ranking every chunk for the logged wordings.

| Step | What the log shows | Verdict |
| --- | --- | --- |
| User | `employee`. The relocation page is open to everyone. | Not a permission problem |
| Rewrites | "remote work from another country policy" and "international remote work location eligibility and employment abroad" | On topic, but neither mentions approval |
| Chunks | Chunk 6677 is there. Chunk 6678, the next one in the same section, isn't. | **The rule never reached Claude** |
| Answer | Every statement is cited, and it claims nothing about approval. | Claude used what it got |

**Where chunk 6678 was lost:** each search passes on its top 30. Its best place in any of the six lists was 109th, so the reranker never saw it either.

| Wording | Vector rank | Keyword rank |
| --- | --- | --- |
| The question | 200 | 288 |
| First rewrite | 910 | 2,210 |
| Second rewrite | 271 | 109 |

**Cause:** chunking. The section was too long for one chunk, so it was split in two. The first half has the 183-day limit. The second half has the approval rule, between sentences about sales roles and underperformance, so it looks like a different topic.

**Why the eval missed it:** the golden question only lists the 183-day passage as its source, so retrieval counts as a success.

**Fix:** answers now also get the chunks on either side of each result, if they are in the same section (`NEIGHBORS` in `config.py`).

| | Without neighbors | With neighbors |
| --- | --- | --- |
| This question, asked 3 times: states the approval rule | 0 of 3 | 3 of 3 |
| All golden questions correct | 40 of 41 | 41 of 41 |
| Tokens Claude reads, all questions | 193,884 | 235,009 (+21%) |

The first row compares the same search results with and without neighbors. The other two compare separate runs (`v3-rerank` and `v4-neighbors`), so they also include normal variation between runs. Claude drafted the grades. Only 4 of the 41 answers cite a neighbor, and this was the only question that went from wrong to right.

**Still open:** the golden question only lists the 183-day passage, so the retrieval score would miss this again. Adding the approval passage would change the scores of earlier runs.

**The most useful log field** was `chunk_ids`. The answer reads well and its citations hold up. Only the list of what Claude saw shows what was missing.
