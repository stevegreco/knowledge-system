# Enterprise RAG Knowledge System

A small knowledge base that answers questions over a document corpus with cited sources. It uses the same patterns enterprise RAG systems rely on. AI agents such as Claude Code and Cursor can query it through an MCP server. This is mainly a learning project, and it stays small enough for one person to build in phases.

To set it up and run it, go to [Getting started](#getting-started).

## Learning goals

By the end, I should be able to explain and demonstrate:

- How documents become searchable vectors (parsing, chunking, embedding, storage)
- How vector search works inside Postgres: distance metrics, exact search, HNSW indexes, and the recall they trade for speed
- How retrieval quality is measured and improved with an evaluation set
- Why hybrid search and reranking beat pure vector search in practice
- How to expose a knowledge base to AI agents as MCP tools
- How permission-aware retrieval keeps restricted content out of answers
- How one system searches several bodies of knowledge, together or one at a time
- How to operate the system: incremental re-ingestion, logging, and debugging bad answers

## Scope

The system ingests a public corpus that resembles enterprise content and serves cited answers through an API. It runs locally in Docker.

**In scope**

- Public content in mixed formats (Markdown, HTML, PDF), grouped into catalogs: GitLab's company knowledge, its product docs, and knowledge bundles in the Open Knowledge Format (OKF), one catalog per bundle. Each search can cover one catalog, several, or all
- Incremental ingestion with metadata on every chunk
- A query API that returns answers with citations to source chunks
- An MCP server so agents such as Claude Code and Cursor can search the knowledge base and get cited answers
- An evaluation set and scoring script
- A web UI built with the Taproot design system (`@taproot-ds`) for searching, inspecting vectors, and asking questions
- Hybrid search, reranking, permission filtering, and query logging in later phases

**Out of scope**

- UI features beyond search, vector inspection, cited answers, corpus totals, and a usage page with token and cost totals (no accounts, chat history, query log, or other admin screens)
- Real authentication or SSO; permissions are simulated with test users and groups
- Connectors to live SaaS systems such as Confluence, SharePoint, or Slack
- Cloud deployment, autoscaling, and multi-tenant isolation. A catalog is a search filter, not a tenant
- Several versions of the same product docs, and a plugin system for catalogs. OKF bundles are the one exception: each describes itself, so they become catalogs without a hand-written entry
- OKF attested computations (running a bundle's SQL or code), writing or editing bundles, and maintenance features such as stale-content reports and review workflows
- Fine-tuning models

## Architecture

Two pipelines share one database. Ingestion writes chunks into Postgres, and the query path reads them back to answer questions. People reach the query API directly; AI agents reach it through the MCP server.

```mermaid
flowchart LR
    SRC[Source corpus] --> ING[Ingest worker]
    ING -->|chunks + vectors| DB[(Postgres + pgvector)]
    USER[User: web UI or CLI] -->|question| API[Query API]
    AGENT[AI agent: Claude Code, Cursor] -->|tool call| MCP[MCP server]
    MCP -->|search / query| API
    API -->|retrieve top-k| DB
    API -->|prompt with chunks| LLM[LLM]
    LLM -->|answer| API
    API -->|answer + citations| USER
    EVAL[Eval harness] -->|golden questions| API
```

The eval harness scores the API's answers on every change.

## Components

Six components, each testable on its own.

### 1. Ingest worker

Starts as a CLI and later becomes a scheduled job. It is idempotent: re-running it only processes what changed. It works on one catalog at a time and never touches the others.

1. Discover documents in the source and record the URI and last-modified time
2. Hash content (SHA-256) and skip documents whose hash hasn't changed
3. Parse to clean text, preserving headings and structure
4. Chunk on headings, then by size (about 400 tokens, 10 to 15% overlap). Prepend the section path to each chunk before embedding. The total must stay under 512 tokens, because the embedding model ignores anything past that
5. Embed in batches and record the embedding model name per chunk
6. Upsert in one transaction: delete the document's old chunks, insert the new ones, update the hash
7. Prune documents that disappeared from the catalog's folder

Failures are isolated per document and recorded in an ingest run log. Parsed text is stored, so re-chunking or re-embedding doesn't require re-parsing.

### 2. Database

Postgres with pgvector. Holds documents, chunks, vectors, metadata, and run logs. Postgres full-text search supplies the keyword side of hybrid search in v2.

### 3. Query API

FastAPI. Embeds the question, retrieves the top-k chunks, builds a prompt that requires citations, calls the LLM, and returns the answer plus cited sources. For answers, it also adds the chunks on either side of each result, if they are in the same section. Every request names a test user and can name the catalogs to search; the default is all. Searches only see the chunks that user may see, whatever the catalog, and every question is logged.

### 4. Evaluation harness

A script. Runs a set of golden questions through the API and reports retrieval hit rate and answer correctness, so every change can be measured against a baseline.

### 5. MCP server

A thin layer over the query API that exposes it as MCP tools: one that returns cited chunks for the calling agent to reason over, and one that returns a full cited answer. Because it calls the API rather than the database, agents get the same retrieval, permission filtering, and logging as everyone else. An agent can choose the catalogs, but not the user.

### 6. Web UI

A small Vite app in `ui/` built from Taproot web components and tokens. It only talks to the query API. It starts as a vector search lab (results with distances, exact vs. HNSW, a 2D map of the vectors) and gains a cited-answer view once `/query` exists. The answer and its cost come first, then each step that led to it: reword, search, rerank, answer. A side panel holds the settings and shows what the corpus consists of, by type, section, and catalog, for the chosen user.

## Data model

Three core tables and two logs. Later phases add columns or JSONB keys rather than new structure.

| Table | Key columns | Purpose |
| --- | --- | --- |
| `documents` | id, catalog, source_uri, title, doc_type, owner, content_hash, parsed_text, access_groups, updated_at | One row per source document, unique by catalog and path; the hash drives incremental ingestion |
| `chunks` | id, catalog, document_id, chunk_index, section_path, text, embedding (vector), embedding_model, metadata (JSONB), access_groups | The retrievable unit, with its own copy of its catalog and who may see it |
| `ingest_runs` | id, catalog, started_at, finished_at, seen, skipped, updated, deleted, failed, errors (JSONB) | Audit trail for each ingestion run |
| `query_log` | id, asked_at, username, caller, question, mode, catalogs, rewrites, chunk_ids, search_ms, answered, answer, citations, answer_ms, cost_usd, error | One row per question, to trace any answer |
| `llm_calls` | id, called_at, trace, caller, run, purpose, model, effort, token counts, milliseconds, cost_usd, stop_reason, error | One row per call to Claude, evals included; `trace` links it to its question |

## Roadmap

There are six phases, and each ends with a measurable gate on the evaluation set. A phase doesn't start until the previous gate is met. The phases are broken into fourteen steps in [docs/learning-path.md](docs/learning-path.md).

| Phase | Deliverables | Exit gate |
| --- | --- | --- |
| v1: Baseline RAG | Docker Compose with Postgres and pgvector; schema; ingest CLI with hashing, structure-aware chunking, and pruning; `/search` endpoint and vector search lab UI; `/query` endpoint with cited answers, shown in the UI; 30 to 50 golden questions and a scoring script | Full corpus ingests and re-runs skip unchanged docs; baseline eval scores recorded |
| Agent access | MCP server with search and query tools; setup for Claude Code and Cursor | Claude Code and Cursor each answer golden questions through the MCP tools, with citations |
| v2: Retrieval quality | Postgres full-text search; hybrid retrieval with reciprocal rank fusion; side-by-side eval report; a reranker if the report shows it is needed | The chosen setup beats the v1 baseline on retrieval hit rate |
| v3: Enterprise controls | Access groups on chunks; query-time permission filtering; test users at three permission levels, including for MCP requests; query logging with latency and cost | Zero restricted chunks returned to unauthorized test users; every query traceable in logs |
| v4: Knowledge catalogs | A catalog on every document and chunk; catalog choice in the API, MCP server, CLI, and UI; GitLab's product docs as a second catalog; golden questions for it | Company questions score no worse when every catalog is searched than when only theirs is; product baseline recorded; still zero leakage |
| v5: OKF bundles | Each OKF bundle found and ingested as a catalog; concept front matter in chunk metadata, with status and original sources in citations; a `read_concept` tool for following links; golden questions for the bundles | Bundle baseline recorded and earlier scores no worse; an agent answers linked questions by following links; still zero leakage |

## Evaluation

Every design change is judged against a fixed golden set of 30 to 50 questions, written before any tuning starts.

Each golden question records the question, the expected answer, and the source documents that contain it. Some questions should have no answer in the corpus, so refusals get tested too.

Metrics tracked per run:

- **Retrieval hit rate @5**: share of questions where a correct source appears in the top 5 chunks
- **Answer correctness**: graded pass/fail, by hand at first, optionally by an LLM judge later
- **Citation accuracy**: share of cited chunks that actually support the answer
- **Permission leakage** (v3): restricted chunks returned to unauthorized users; the target is zero
- **Latency and cost per query** (v3)

Target numbers get set after the v1 baseline is measured.

## Tech stack

The stack uses tools common in enterprise deployments and keeps the number of moving parts low.

| Area | Choice | Why |
| --- | --- | --- |
| Language | Python | Dominant ecosystem for RAG and ML tooling |
| Vector store | Postgres with pgvector | Many companies already run Postgres; vectors, metadata, and full-text search in one place |
| API | FastAPI | Lightweight, typed, easy to test |
| Web UI | Vite with `@taproot-ds/web-components` and `@taproot-ds/tokens` | Real design system components with no framework to learn on the side; `@taproot-ds/spec` gives agents the component contracts |
| Agent access | MCP Python SDK | MCP is the standard tool protocol supported by Claude, Cursor, and other agents |
| Embeddings | Local sentence-transformers model to start | Free and fast to iterate on; swap for a hosted model later to compare |
| Parsing | Markdown natively; trafilatura for HTML, pdfplumber for PDF | Parsing quality strongly affects retrieval |
| LLM | Any hosted LLM API | Only used for the final answer step |
| Packaging | Docker Compose | Reproducible local setup |

Deliberate decisions:

- No orchestration framework (LangChain, LlamaIndex) in v1, so I understand each step before abstracting it
- Store the embedding model name with every vector so re-embedding is safe
- Keep parsing separate from embedding so either can change on its own
- Optional later experiment: swap pgvector for a dedicated vector database (Qdrant or Weaviate) and compare

## Getting started

Run every command from the repo root.

### Prerequisites

- [uv](https://docs.astral.sh/uv/), which also installs Python if needed
- Docker, running
- make, git, curl, and rsync (on a Mac, they come with the Xcode command line tools or macOS)
- Node 22.12 or later and [pnpm](https://pnpm.io), for the web UI
- A Claude API key from [console.anthropic.com](https://console.anthropic.com), for cited answers. Vector, keyword, and hybrid search work without one

### Set up

```bash
make setup
```

This installs the dependencies, creates `.env`, downloads the corpus (about 270 MB: the handbook and GitLab's product docs), starts Postgres on port 5432, and loads the corpus into it. The first run takes several minutes. It's safe to repeat: it keeps your `.env`, doesn't download the corpus again, and skips files that are already loaded.

Two steps are manual:

1. Set `ANTHROPIC_API_KEY` in `.env`. The other defaults work as they are.
2. Download GitLab's fiscal year 2026 10-K as a PDF from [ir.gitlab.com](https://ir.gitlab.com), which blocks scripts. Save it as `data/raw/corpus/pdf/gitlab-10-k.pdf`, then run `make ingest`. Some golden questions depend on it.

### Run

Start the database, the API, and the UI, then open http://localhost:5173. Ctrl-C stops the API and the UI. The API's own docs are at http://localhost:8000/docs.

```bash
make dev
```

To ask a question from the terminal instead (needs the database and the API key, but not the API server):

```bash
uv run ask "How much is the DZ award worth?"
```

It searches every catalog. To search one, add `--catalog company` or `--catalog gitlab-docs`.

It asks as `employee`, the test user who can see the least. To ask as another, put `KNOWLEDGE_USER=people-partner` or `KNOWLEDGE_USER=executive` in front.

Every question is logged. The log contains restricted answers, so it isn't available through the API:

```bash
uv run python scripts/show_log.py        # the latest questions; add an ID for everything behind one
```

`make test` runs the tests, and `make stop` stops the database and keeps its data. Run `make` to list every command, or read the [Makefile](Makefile) to see what each one runs.

To delete the database and start over, run `docker compose down -v`, then `make ingest`.

### After a change

| What changed | Run |
| --- | --- |
| Corpus files, `sql/schema.sql`, or a catalog's access rules in `catalogs.py` | `make ingest` |
| Chunking, parsing, a catalog's cleanup rules, or the embedding model | `uv run ingest --force` |
| `.env` | Restart the API |

Both load every catalog. To load one, use `uv run ingest --catalog company`, with `--force` if needed. After changing the embedding model, reload them all: search refuses to run on vectors from two models.

`make corpus` updates the corpus to the latest handbook and the latest fixes to the product docs. To move to another GitLab version, change `BRANCH` in [scripts/download_gitlab_docs.sh](scripts/download_gitlab_docs.sh) and the version in the catalog's description. That can change eval results, so compare runs on the same corpus.

Most settings are in [src/knowledge/config.py](src/knowledge/config.py), and the catalogs with their access and cleanup rules in [src/knowledge/catalogs.py](src/knowledge/catalogs.py). An embedding model with a vector length other than 384 needs its own database.

### Switch to a hosted embedding model

`EMBEDDING_MODEL` picks the model, and a name that starts with `voyage-` uses Voyage's API. Each model gets its own database, so after the first load, switching only takes two settings. The chunks are the same for both.

1. Set `VOYAGE_API_KEY` in `.env`. For a key limited to one region, such as the US, or a key from voyageai.com, also set `VOYAGE_URL` (see `config.py`).
2. Add a payment method to the Voyage account. Without one, it allows 3 requests and 10,000 tokens a minute, and most of the load fails. The first 200 million tokens are still free.
3. Create the database:

```bash
docker compose exec db createdb -U knowledge knowledge_voyage
```

4. In `.env`, set `EMBEDDING_MODEL=voyage-4-large` and end `DATABASE_URL` with `/knowledge_voyage`. Then run `make ingest` and restart the API. If documents failed, run it again: it only retries those.

To switch back, restore both settings and restart the API. With only one of the two changed, search and ingest stop with an error.

Every chunk and every question goes to Voyage, including restricted documents. MongoDB can use that data for training unless you turn it off in the Atlas organization settings. The usage report and the question log are kept per database, so add up both for the month's total.

### Verify a change

Every check here is free: no Claude calls. Before a change, record what search returns; after it, check everything:

```bash
make snapshot
```

```bash
make verify
```

`make verify` runs, in about 3 minutes:

1. A syntax check of every Python file, then the tests, including one that checks a fresh database comes out the same as the one in use
2. The golden questions' quotes against the parsed corpus, for both question sets
3. `eval/snapshot.py check`: every golden question, in each free mode, as two users, through the code and through the API, must return exactly the chunks it did at `make snapshot`
4. `eval/leakage.py`: no test user gets a restricted chunk through the API, the MCP server, the map, or neighbors, and every request is logged

It starts its own API on port 8001, so `make dev` can keep running. A refactor should pass as is. A change meant to alter rankings, such as a retrieval setting, will change the chunks: run `make verify LOOSE=--loose`, which only fails if a question lost a passage hit, then measure it with `eval/compare.py` and `make snapshot` again. Re-ingesting gives chunks new ids, so run `make snapshot` after `make ingest` too.

### Explore and evaluate

| Command | What it does |
| --- | --- |
| `uv run python scripts/embeddings_demo.py` | Compares embeddings with word overlap on a few sentences |
| `uv run python scripts/show_chunks.py finance/expenses.md` | Prints one document's chunks |
| `uv run python scripts/compare_hnsw.py` | Compares HNSW with exact search: recall, speed, query plans |
| `uv run python eval/check_golden.py` | Checks the golden questions against the corpus |
| `uv run python eval/retrieval.py` | Reports retrieval hit rate @5. Add `--save NAME` to keep the result |
| `uv run python eval/compare.py` | Compares the retrieval modes and overwrites `eval/results/v2-retrieval.md`. With `--claude`, it adds rewriting and reranking (about 11 cents) and overwrites `v3-retrieval.md` instead. `--save NAME` writes `NAME.md` and leaves both alone |
| `uv run python eval/leakage.py` | Checks that no test user gets a chunk they may not see, through the API or MCP. The API must be running |
| `uv run python scripts/usage.py` | Tokens and cost this month: by day and model, by job, and by who asked. The UI shows the same at http://localhost:5173/usage.html |
| `uv run python scripts/check_usage.py` | Checks those numbers. With `--live`, it also compares them with Anthropic's token counter (about 2 cents) |

To measure answers, ask Claude all the golden questions (this costs money), grade them yourself, then write the report. Pick a new name for each run: an existing name only asks the questions missing from it.

```bash
uv run python eval/answers.py run my-run
```

```bash
uv run python eval/answers.py grade my-run
```

```bash
uv run python eval/answers.py report my-run
```

To compare models, let another one answer from the chunks of an earlier run, so that only the model differs. Grade it, then put the runs side by side:

```bash
uv run python eval/answers.py run haiku --model claude-haiku-5-5 --chunks-from v4-neighbors
```

```bash
uv run python eval/models.py v4-neighbors haiku
```

### Use it from an AI agent

The MCP server gives agents two tools: `search_knowledge` (passages, free) and `ask_knowledge` (a finished answer, about 1.5 cents). The agent starts the server itself, but the API has to be running:

```bash
uv run uvicorn knowledge.api:app
```

- **Claude Code** reads [.mcp.json](.mcp.json). Start a new session in this folder and approve the `knowledge` server.
- **Cursor** reads [.cursor/mcp.json](.cursor/mcp.json). Open this folder and turn on `knowledge` in the MCP settings, or run `cursor-agent mcp enable knowledge`.

Agents see what `employee` sees. To change that, edit `KNOWLEDGE_USER` in the same file and restart the agent's MCP server.

When testing with golden questions, tell the agent to use only the knowledge tools. Otherwise it can read the answers in `eval/golden.jsonl`.

## Decisions

- [x] **Corpus:** the [GitLab handbook](https://handbook.gitlab.com), company-operations slice: company, people, total rewards, finance, legal, leadership, communication, hiring, and tools (about 500 Markdown pages, 110 HTML pages, and 2 PDFs). It is real company knowledge, and finance, legal, and people content give natural restricted groups for v3. Markdown comes from the handbook git repo, the legal section is fetched as rendered HTML, and PDFs are a legal DPA from the repo plus GitLab's latest 10-K. Download with `scripts/download_corpus.sh`.
- [x] **Time budget:** move fast; no fixed dates per phase.
- [x] **LLM:** Claude, defaulting to `claude-sonnet-5-5`, set in `.env`. It matched Opus 5.5 on the golden questions at half the price ([comparison](eval/results/models.md)). Cost ceiling: $20 per month.
- [x] **Embeddings:** local `BAAI/bge-small-en-v1.5` via sentence-transformers (384 dimensions, 512-token input limit). Anthropic doesn't offer an embedding model.
- [x] **UI:** a web UI built with the Taproot design system, using its web components, starting in step 4. JavaScript tooling uses `pnpm`.
- [x] **Focus:** embeddings and vector storage and search get the most depth, so they have their own step.
- [x] **Grading:** by hand first. LLM-as-judge stays a stretch experiment.
- [x] **Python tooling:** `uv`.
- [x] **Catalogs:** `company` for the handbook, legal pages, and annual report, and `gitlab-docs` for the product. Another product later gets its own catalog. They are defined in `CATALOGS` in `catalogs.py`. A catalog says what to search, and access groups say what a user may see, so choosing a catalog never grants access. All catalogs share the same tables, because separate ones make searching across them harder.
- [x] **Product docs slice:** the `user`, `ci`, `security`, and `subscriptions` folders of `doc/` in the [GitLab repo](https://gitlab.com/gitlab-org/gitlab) (about 1,150 pages and 15,000 chunks; CC BY-SA 4.0). Downloaded as one archive per folder with `scripts/download_gitlab_docs.sh`, because GitLab often refuses to clone a repo this large. Pinned to a release branch, now 19.6, because the main branch describes unreleased features. The full docs are about 52,000 chunks, and two GraphQL reference pages make up 6,350 of them.
- [x] **OKF bundles:** the enterprise plans 50 to 100 knowledge bundles in the [Open Knowledge Format](https://github.com/open-knowledge-format/open-knowledge-format), so v5 makes each bundle a catalog. OKF packages knowledge but leaves finding it to the agent, which stops working at that many bundles. The stand-in is the seven bundles in [ghchinoy/okf-bundles](https://github.com/ghchinoy/okf-bundles) (CC0), pinned to one commit and downloaded with `scripts/download_okf_bundles.sh` into `data/raw/okf/`.

## Working principles

- Treat this as a learning project: each work item names the concept it teaches, not just what it builds.
- Break each phase into tasks small enough to finish in one sitting, each with acceptance criteria tied to the eval metrics.
- Keep the phase gates. They are the main defense against tuning without measuring.
- Check any new scope against the out-of-scope list instead of quietly absorbing it.
