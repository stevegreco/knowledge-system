-- The contract between ingestion (writes) and search (reads). Safe to run repeatedly.

CREATE EXTENSION IF NOT EXISTS vector;

-- One row per source file. content_hash decides whether a re-run can skip it.
CREATE TABLE IF NOT EXISTS documents (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_uri   text NOT NULL UNIQUE,      -- path inside data/raw/corpus
    title        text NOT NULL,
    doc_type     text NOT NULL,             -- markdown | html | pdf
    owner        text,                      -- top-level handbook section, e.g. finance
    content_hash text NOT NULL,             -- SHA-256 of the raw file
    parsed_text  text NOT NULL,             -- clean text with # headings, before chunking
    updated_at   timestamptz NOT NULL DEFAULT now()
);

-- The unit of retrieval. 384 is fixed by the embedding model (bge-small-en-v1.5):
-- a model with another vector length needs a new column and a full re-embed.
CREATE TABLE IF NOT EXISTS chunks (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id     bigint NOT NULL REFERENCES documents ON DELETE CASCADE,
    chunk_index     int NOT NULL,           -- order within the document
    section_path    text NOT NULL,          -- "Title > Section > Subsection"
    text            text NOT NULL,
    embedding       vector(384) NOT NULL,   -- of section_path + text
    embedding_model text NOT NULL,
    metadata        jsonb NOT NULL DEFAULT '{}',
    UNIQUE (document_id, chunk_index)
);

-- One row per ingest run.
CREATE TABLE IF NOT EXISTS ingest_runs (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,                -- stays empty if the run crashed
    seen        int NOT NULL DEFAULT 0,
    skipped     int NOT NULL DEFAULT 0,
    updated     int NOT NULL DEFAULT 0,     -- new or changed documents
    deleted     int NOT NULL DEFAULT 0,
    failed      int NOT NULL DEFAULT 0,
    errors      jsonb NOT NULL DEFAULT '[]'
);

-- Approximate nearest-neighbor index. It only serves the operator it was built for:
-- vector_cosine_ops means ORDER BY embedding <=> ..., not <-> (L2) or <#> (inner product).
-- m: links per vector in the graph. ef_construction: how hard the build looks for good links.
-- Both are fixed at build time; to change them, DROP INDEX chunks_embedding_hnsw and re-run ingest.
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw ON chunks
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- Keyword search. Postgres fills this in from the text: lowercased, stemmed, no stop words.
-- Added with ALTER so that databases from before step 7 get it too, without re-embedding.
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS tsv tsvector
    GENERATED ALWAYS AS (to_tsvector('english', section_path || ' ' || text)) STORED;

-- An inverted index: word -> the chunks that contain it.
CREATE INDEX IF NOT EXISTS chunks_tsv_gin ON chunks USING gin (tsv);

-- Who may see a document. The chunks carry their own copy, so a search can filter without a join.
-- The default is nobody: a row that was never labelled stays hidden instead of leaking.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS access_groups text[] NOT NULL DEFAULT '{}';
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS access_groups text[] NOT NULL DEFAULT '{}';

-- One row per question. chunk_ids are in the order Claude saw them, so citation [1] is the first.
-- Re-ingesting a changed document gives its chunks new ids, so old rows can then point to nothing.
CREATE TABLE IF NOT EXISTS query_log (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    asked_at   timestamptz NOT NULL DEFAULT now(),
    username   text NOT NULL,
    caller     text NOT NULL,               -- ui | mcp | cli | eval | api
    question   text NOT NULL,
    mode       text NOT NULL,               -- vector | keyword | hybrid | rewrite | rerank
    rewrites   text[] NOT NULL,
    chunk_ids  bigint[] NOT NULL,
    search_ms  real,                        -- embedding, database, rewriting, and reranking
    answered   boolean,                     -- empty for a search without an answer
    answer     text,
    citations  int[] NOT NULL,
    answer_ms  real,
    cost_usd   numeric(10, 6) NOT NULL,
    error      text
);

-- One row per call to Claude, written as soon as the reply arrives, so a later failure can't hide it.
-- It holds no text, only counts. cost_usd uses the price on the day, so a price change keeps history right.
CREATE TABLE IF NOT EXISTS llm_calls (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    called_at          timestamptz NOT NULL DEFAULT now(),
    trace              uuid,                   -- same as query_log.trace: one question makes up to 3 calls
    caller             text NOT NULL,          -- ui | mcp | cli | eval | api | script
    run                text,                   -- which eval run
    purpose            text NOT NULL,          -- rewrite | rerank | answer
    model              text NOT NULL,
    effort             text NOT NULL,
    input_tokens       int NOT NULL,           -- not counting cached ones
    cache_write_tokens int NOT NULL,
    cache_read_tokens  int NOT NULL,
    output_tokens      int NOT NULL,           -- including thinking
    thinking_tokens    int NOT NULL,
    milliseconds       real NOT NULL,
    cost_usd           numeric(10, 6) NOT NULL,
    stop_reason        text,                   -- end_turn is the only good one
    message_id         text,                   -- Anthropic's id for the reply
    error              text
);
ALTER TABLE query_log ADD COLUMN IF NOT EXISTS trace uuid;
