# Learning path

The project is split into fourteen steps, worked through in order. Each step covers one part of the system and ends with something you can run. Each one has:

- **Concepts**: what you should understand when it's done
- **Build**: the smallest thing that makes those concepts concrete
- **Done when**: checks you can run or show
- **Check your understanding**: a few questions to answer in your own words

Phase gates come from the [README roadmap](../README.md#roadmap): don't start a phase until the previous gate is met.

| # | Step | Phase |
| --- | --- | --- |
| 1 | Foundations: corpus, setup, database, embeddings | 0: Foundations |
| 2 | Golden question set | 0: Foundations |
| 3 | Ingestion pipeline | v1: Baseline RAG |
| 4 | Vector search lab: storage, indexes, and the web UI | v1: Baseline RAG |
| 5 | Cited answers and the v1 baseline | v1: Baseline RAG (gate) |
| 6 | MCP server for agents | Agent access (gate) |
| 7 | Hybrid search and reranking | v2: Retrieval quality (gate) |
| 8 | Permissions and query logging | v3: Enterprise controls (gate) |
| 9 | Catalogs | v4: Knowledge catalogs |
| 10 | GitLab product docs | v4: Knowledge catalogs |
| 11 | Measuring across catalogs | v4: Knowledge catalogs (gate) |
| 12 | OKF bundles as catalogs | v5: OKF bundles |
| 13 | Concept metadata in citations | v5: OKF bundles |
| 14 | Following links between concepts | v5: OKF bundles (gate) |
| — | Stretch experiments | Optional |

---

## 1 · Foundations: corpus, setup, database, embeddings

**Concepts:**
- The corpus decides what you get to learn: format mix, size, and access boundaries.
- An embedding model maps text to a fixed-length vector, and similar meanings land near each other.
- pgvector adds a `vector` column type and distance operators to Postgres, so vectors live next to normal data.

**Build:**
- Pick a corpus and answer the README's open questions, with a one-line reason for each
- A download script that fetches the corpus into a local folder (ignored by git)
- A Python project with pinned dependencies, a passing empty test, and `.env.example`
- `docker-compose.yml` with Postgres + pgvector and a named volume
- A small script that embeds 10 to 15 sentences with a local sentence-transformers model and prints cosine similarities for a few queries

**Done when:** the corpus downloads with one command, `docker compose up` starts the database, and the embeddings script shows one pair where embeddings beat keyword matching and one where they fail.

**Check your understanding:**
- Why must every vector in a column come from the same model?
- What is the difference between L2 and cosine distance?
- What part of the corpus could act as "restricted" content later?

## 2 · Golden question set

**Concepts:** Evaluation comes before tuning. A fixed question set turns "seems better" into a number.

**Build:** `eval/golden.jsonl` with 30 to 50 questions. Each has the question, the expected answer, and the source document(s). Include single-fact lookups, questions needing two documents, questions phrased differently from the source, and about 5 with no answer in the corpus.

**Done when:** the file loads with a few lines of Python and includes no-answer questions.

**Check your understanding:**
- Why write these before building retrieval?
- Which questions do you expect pure vector search to get wrong?

---

## 3 · Ingestion pipeline

**Concepts:**
- The schema is the contract between ingestion and querying, and the vector dimension is fixed by the embedding model.
- Content hashing makes ingestion incremental: only changed documents get reprocessed.
- Parsing quality is the biggest lever on retrieval quality.
- Chunks are the unit of retrieval. Their size and boundaries decide what can be found and quoted.
- Transactional upserts keep the index consistent with the source.

**Build:** one ingest CLI command that:
- Creates the `documents`, `chunks`, and `ingest_runs` tables from the README data model (a plain `.sql` migration)
- Walks the corpus, hashes each file, and skips unchanged ones
- Parses Markdown, HTML, and PDF to clean text that keeps headings, stored in `documents.parsed_text`
- Chunks on headings, then by size (about 400 tokens, 10 to 15% overlap), prepending the section path and staying under the model's 512-token limit
- Embeds in batches and, per document in one transaction, replaces its chunks and updates the hash
- Prunes documents that left the source and logs per-document failures without stopping the run

**Done when:** the full corpus ingests, a re-run reports everything skipped, editing one file reports 1 updated, deleting one removes its chunks, and you can print one document's chunks and explain the boundaries.

**Check your understanding:**
- Why hash content instead of trusting the last-modified time?
- What goes wrong with chunks that are too small? Too large?
- Why prepend the section path before embedding?
- What would a reader see if the delete and insert weren't in one transaction?

---

## 4 · Vector search lab

The step with the most depth: how vectors are stored, compared, and searched.

**Concepts:**
- Retrieval is a nearest-neighbor query: embed the question, then order chunks by distance.
- L2, cosine, and inner product are different distances. On normalized vectors they give the same ranking.
- Exact search compares against every row. An HNSW index walks a graph instead, trading a little recall for a lot of speed.
- `m` and `ef_construction` shape the index when it's built; `ef_search` sets how hard each query looks.

**Build:**
- A search function that embeds a question and returns the top-k chunks with distance, document, and section path
- An HNSW index, and a script that compares it with exact search: recall@10 and latency at several `ef_search` values, plus the `EXPLAIN ANALYZE` plans
- A FastAPI app with `POST /search`, which makes no LLM call
- A web UI in `ui/` (Vite and Taproot web components): a search box, top-k, distance metric, an exact/HNSW switch, and results with their distances
- A 2D map of the chunk vectors (PCA with numpy) that shows where a query lands among its neighbors
- Retrieval hit rate @5 on the golden set, with a miss list

Comparing index settings against exact search is measurement, not tuning. Changes meant to raise the hit rate wait for step 7.

**Done when:** the UI shows ranked chunks for a question, you can show a query where HNSW and exact search differ (or that none do at this size), and the retrieval hit rate is saved to a file.

**Check your understanding:**
- What does "approximate" mean in approximate nearest neighbor?
- Why do cosine and L2 give the same ranking on normalized vectors?
- Why might Postgres ignore the HNSW index and scan the table?
- What does a 2D map of 384-dimensional vectors hide?

---

## 5 · Cited answers and the v1 baseline

**Concepts:**
- Measure retrieval separately from answers, so you know which half to blame.
- The prompt is the contract with the LLM: answer only from the provided chunks, cite them, and refuse when they don't contain the answer.

**Build:**
- An answer function that sends numbered chunks to Claude, gets an answer with citations, and validates the citation numbers
- A CLI (`ask "question"`) and `POST /query`
- An answer view in the UI, with citations that open the chunk they point to
- An eval script that adds answer results you grade pass/fail to the step 4 hit rate, saved as the v1 baseline

**Done when (v1 gate):** `ask` and the UI both return cited answers, a no-answer question gets a refusal, and the baseline scores are saved to a file.

**Check your understanding:**
- When an answer is wrong, how do you tell a retrieval failure from a generation failure?
- What in the prompt pushes Claude to refuse instead of guessing?

---

## 6 · MCP server for agents

**Concepts:** MCP gives an AI agent tools. The agent reads each tool's name, description, and input schema to decide when to call it, so those descriptions work like a prompt.

**Build:**
- An MCP server (MCP Python SDK, stdio) with `search_knowledge` (cited chunks) and `ask_knowledge` (full cited answer), both calling the API
- Register it for Claude Code (`.mcp.json`) and Cursor (`.cursor/mcp.json`), with setup steps in the README

**Done when (agent access gate):** Claude Code and Cursor each answer five golden questions through the MCP tools, with citations in their replies.

**Check your understanding:**
- When is an agent better off with raw chunks than a finished answer?
- Why does the MCP server call the API instead of Postgres directly?

---

## 7 · Hybrid search and reranking

**Concepts:**
- Group failures by cause before choosing a fix.
- Keyword search finds exact terms, names, and IDs that embeddings blur.
- Reciprocal rank fusion combines rankings, because vector and keyword scores aren't on the same scale.
- Question rewriting bridges the gap between everyday words and policy terms.
- A reranker (a cross-encoder or an LLM) is more accurate than embeddings but too slow for the whole corpus, so it reorders a short list.

**Build:**
- Label each v1 miss by cause (bad parse, bad chunk, vocabulary mismatch, exact term lost, generation error)
- A `tsvector` column with a GIN index and a keyword search function
- Hybrid retrieval with RRF
- A side-by-side report: vector, keyword, and hybrid, with hit rate @5, latency, and the ceiling for a reranker (passage in the top 30)
- Question rewriting and an LLM reranker for answers (added after testing: rewriting gets missing passages onto the list, reranking moves them up)
- Neighboring chunks for answers (added after step 8's [trace](bad-answer-trace.md) found a rule in the other half of a split section)

**Done when (v2 gate):** the chosen setup beats the v1 baseline on hit rate @5, and the report shows the latency cost.

**Check your understanding:**
- Why fuse ranks rather than normalize scores?
- Why not use a reranker for first-stage retrieval?
- Which failures did no retrieval change fix?

---

## 8 · Permissions and query logging

**Concepts:**
- Permissions belong on the data at ingestion time, not bolted on at answer time.
- Filter before ranking, not after. Post-filtering returns too few results or leaks restricted content.
- Every answer should be traceable to the chunks, user, latency, and cost that produced it.

**Build:**
- Access groups on documents, copied into chunk metadata, and three test users at different permission levels
- Golden questions whose answers are restricted, and a leakage check in the eval
- Permission filtering inside the SQL for both vector and keyword search, with the user passed through the API and MCP server
- A `query_log` table written on every request (question, user, caller, chunk IDs, latency, token cost, answer), then a written trace of one bad answer

**Done when (v3 gate):** zero restricted chunks reach unauthorized test users across the eval, including through MCP, and every query is in the log.

**Check your understanding:**
- What goes wrong if you retrieve the top 5 and then remove restricted chunks?
- Which log field mattered most when tracing the bad answer?

---

## 9 · Catalogs

**Concepts:**
- A catalog is what the asker wants to search. An access group is what they may see. Both are filters in the SQL, but only one is about security.
- Sharing one set of tables makes searching across catalogs a filter instead of a merge.
- Pruning needs a boundary: "not in this folder" must not mean "delete it from every catalog".

**Build:** the handbook stays the only content, so any change in the scores is a bug.
- A `CATALOGS` setting in `config.py`: name, description, folder, access rules, and parser cleanup rules for each
- A `catalog` column on documents and chunks, with documents unique by catalog and path. Existing rows become `company` without re-embedding
- `ingest --catalog NAME`, with skipping, relabeling, and pruning limited to that catalog, and the catalog in the run log
- A `catalogs` filter in the vector, keyword, and neighbor queries. The default is all
- Catalog descriptions in the rewrite, rerank, and answer prompts and the MCP instructions, instead of wording that assumes the handbook
- Catalog choice in the API, MCP tools, CLI, and UI, a catalog badge on each result, and the choice in `query_log`

**Done when:** retrieval scores for the free modes are the same before and after, the leakage check is still zero, and a test shows that ingesting one catalog leaves another untouched.

**Check your understanding:**
- Why may an agent choose the catalog, but not the user?
- What would today's prune step do if you pointed `ingest` at a second folder?

## 10 · GitLab product docs

**Concepts:**
- Every docs site has its own markup, and a parser can lose content without an error.
- Docs describe a version. Answers are only right for the version you loaded.

**Build:**
- A download script: one archive per folder of the slice in the README's decisions, from a release branch. Not a git clone, which GitLab often refuses for a repo this large, and not page by page, which gets rate-limited
- Cleanup rules for this catalog. Today `{{< ui text="GitLab Duo" >}}` disappears from instructions, and `{{< yes >}}` and `{{< no >}}` leave table cells empty
- Skip redirect stubs (pages with `redirect_to:`)
- Ingest it as `gitlab-docs`, after reading the parsed text of a sample of pages

**Done when:** the catalog ingests, a re-run skips everything, the sampled pages keep their button names and yes/no cells, and the UI can search either catalog or both.

**Check your understanding:**
- Why did the parser's losses not show up as failed documents?
- What would adding a third catalog take?

## 11 · Measuring across catalogs

**Concepts:**
- More content means more wrong passages that look right. "I got turned down for a job. When can I try again?" is close to retrying a CI job.
- Choosing the right catalog is a retrieval decision, so measure it before automating it.

**Build:**
- 20 to 25 golden questions, written before any tuning: product lookups, questions that need both catalogs, ambiguous ones, and some with no answer. Recheck that the existing no-answer questions still have none
- A report for each retrieval mode that searches the right catalog, the wrong one, and all of them
- Only if searching all of them hurts: search each catalog separately and fuse the rankings, or have a small model pick the catalog. Measure before and after

A first test pooled a larger slice (37,500 chunks) with the handbook, using vector search only. Company passages in the top 5 went from 24 to 23 of 36. Hybrid search and reranking haven't been tested.

**Done when (v4 gate):** company questions score no worse across all catalogs than in `company` alone, the product baseline is saved, and the leakage check is still zero.

**Check your understanding:**
- Why does searching the wrong catalog belong in the report?
- When does it pay to ask "which product?" instead of searching everything?

---

## 12 · OKF bundles as catalogs

The enterprise plan is 50 to 100 bundles in the [Open Knowledge Format](https://github.com/open-knowledge-format/open-knowledge-format) (OKF), with one system that searches all of them. OKF packages knowledge but says nothing about finding it: it expects an agent to read a bundle's `index.md` and follow links. That stops working once there are too many bundles to read, and this system fills that gap. The stand-in for the enterprise bundles is [ghchinoy/okf-bundles](https://github.com/ghchinoy/okf-bundles): seven bundles, English, CC0.

**Concepts:**
- A bundle describes itself. The root `index.md` has a title and a description, so catalogs can be found in the data instead of written in `config.py`.
- Not every Markdown file is knowledge. In OKF, a concept is a `.md` file whose front matter has a `type`. `index.md` and `log.md` are for navigation and history.
- With many catalogs, picking the right one is a retrieval problem, and the descriptions do the routing.

**Build:**
- A download script pinned to one commit, mirroring each bundle into `data/raw/okf/<bundle>/`
- Every folder in `data/raw/okf/` with an `index.md` becomes a catalog, named after the folder, described by its title and description
- Ingestion keeps only concepts in those catalogs
- 15 to 20 golden questions on the bundles, written before any tuning: single-bundle lookups, questions that span two bundles, ones close to another bundle's topic, and some with no answer
- The step 11 report for the bundle questions: the right bundle, the wrong one, and all catalogs

**Done when:** the seven bundles ingest with no hand-written catalog entries, a re-run skips everything, no `index.md` is a document, the bundle baseline is saved, and company and product questions score no worse with all nine catalogs searched.

**Check your understanding:**
- What would change in this step for 100 bundles instead of 7? What would break first?
- Why does a bundle's description matter more than any one concept's?

## 13 · Concept metadata in citations

Most OKF metadata serves the people and agents who maintain a bundle: `stale_after` schedules a re-check, and `verified` and `generated` record reviews. In these bundles, every concept is verified and every stale date is historical, and deprecated concepts already say so in their text. So this step keeps the metadata and shows the parts a reader needs, without filters. Filtering or ranking by it waits until the eval shows a wrong answer it would prevent.

**Concepts:**
- Front matter is metadata the author already wrote. Keeping it costs little, and later steps can use it.
- `deprecated` means "don't follow this", not "this is false". Some deprecated concepts are history that questions still need, such as the original Challenger O-ring joint.
- Citing the bundle file is not citing the source. `sources` names where the knowledge came from.

**Build:**
- Read concept front matter as YAML into chunk metadata
- Citations in the API, MCP tools, and UI show a concept's type, its status and replacement (`superseded_by`) when deprecated, and its original sources
- Claude sees a deprecated concept's status in the answer prompt, so it can say what replaced it

**Done when:** "Which RFC replaced TLS 1.2?" is answered with RFC 8446 and cites rfc-editor.org, and the bundle baseline is unchanged.

**Check your understanding:**
- Why show deprecation instead of filtering it out?
- What would have to be true of the enterprise bundles before a trust filter is worth building?

## 14 · Following links between concepts

**Concepts:**
- Search finds where to start, and links let an agent explore from there. That is the part of OKF that retrieval doesn't replace.
- OKF links are untyped, directed edges. A path starting with `/` is relative to the bundle root, any other path to the file's folder.
- An agent can follow a link into content it may not see, so navigation needs the same permission filter as search.

**Build:**
- A `read_concept` MCP tool and API endpoint: a concept's text, metadata, and its links resolved to concept paths, filtered by the user's access
- Golden questions that need two concepts linked to each other, answered by an agent through the MCP tools

**Done when (v5 gate):** an agent answers the linked questions by searching and then following links, the bundle baseline holds, and the leakage check is still zero.

**Check your understanding:**
- When should an agent follow a link instead of searching again?
- What does a broken link tell you about a bundle, and why must the tool tolerate it?

---

## Stretch experiments (optional)

Pick any, one at a time, each measured against the latest eval:

- LLM-as-judge for answer grading, checked against your manual grades
- Swap the local embedding model for a hosted one and compare
- Run ingestion as a scheduled job
- Swap pgvector for Qdrant or Weaviate and compare
