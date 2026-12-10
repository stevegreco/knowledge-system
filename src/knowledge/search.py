"""The two searches: by meaning (vectors) and by word (full text). retrieve.py combines them."""

import time
from dataclasses import dataclass, field

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from knowledge.config import DATABASE_URL, EF_SEARCH, EMBEDDING_MODEL, NEIGHBORS, TOP_K

# pgvector's distance operators. Smaller always means closer.
METRICS = {
    "cosine": "<=>",  # 1 - cosine similarity: compares direction only
    "l2": "<->",  # straight-line distance
    "inner_product": "<#>",  # the negative inner product, so that smaller is still closer
}

# The inner query finds the neighbors. Joining afterwards keeps it simple enough to use the index.
# && means "have a group in common". It sits next to LIMIT on purpose: filtering the finished top 10
# in Python would return fewer than 10, and one forgotten filter would leak.
SEARCH_SQL = """
    SELECT c.id, c.distance, d.source_uri, d.title, d.doc_type, c.section_path, c.text,
           (c.metadata->>'legacy')::boolean, c.access_groups
    FROM (SELECT *, embedding {op} %(vector)s AS distance
          FROM chunks WHERE access_groups && %(groups)s
          ORDER BY embedding {op} %(vector)s LIMIT %(k)s) c
    JOIN documents d ON d.id = c.document_id
    ORDER BY c.distance, c.id
"""

# plainto_tsquery joins the words with & (all of them must match), which finds nothing for most
# full questions. Swapping in | matches any word, and ts_rank puts chunks with more of them first.
# Unlike BM25, ts_rank doesn't know that "2703" is a rarer word than "order".
KEYWORD_SQL = """
    WITH q AS (SELECT replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery AS words)
    SELECT c.id, c.embedding <=> %(vector)s, d.source_uri, d.title, d.doc_type, c.section_path, c.text,
           (c.metadata->>'legacy')::boolean, c.access_groups
    FROM q, chunks c JOIN documents d ON d.id = c.document_id
    WHERE c.tsv @@ q.words AND c.access_groups && %(groups)s
    ORDER BY ts_rank(c.tsv, q.words) DESC, c.id
    LIMIT %(k)s
"""

# A long section is split into several chunks, and a rule can sit in a half that doesn't look like
# the question. The same filter applies here: this is one more way to reach a chunk.
NEIGHBOR_SQL = """
    SELECT DISTINCT n.id, n.embedding <=> %(vector)s, d.source_uri, d.title, d.doc_type, n.section_path, n.text,
           (n.metadata->>'legacy')::boolean, n.access_groups, true
    FROM chunks c
    JOIN chunks n ON n.document_id = c.document_id AND n.section_path = c.section_path
                 AND abs(n.chunk_index - c.chunk_index) <= %(distance)s
    JOIN documents d ON d.id = n.document_id
    WHERE c.id = ANY(%(ids)s) AND n.id <> ALL(%(ids)s) AND n.access_groups && %(groups)s
    ORDER BY n.id
"""


@dataclass
class Hit:
    chunk_id: int
    distance: float  # to the wording that found it, so not comparable between rewrites
    source_uri: str
    title: str
    doc_type: str  # markdown, html, or pdf
    section_path: str
    text: str
    legacy: bool
    access_groups: list[str] = field(default_factory=list)
    neighbor: bool = False  # not found by the search, but next to a chunk that was


@dataclass
class SearchResult:
    hits: list[Hit]
    used_index: bool  # what Postgres really did, which may not be what was asked for
    milliseconds: float  # database time only, without embedding the question
    rewrites: list[str] = field(default_factory=list)  # other wordings that were searched too
    claude_ms: float = 0  # time spent rewriting and reranking


def connect() -> psycopg.Connection:
    conn = psycopg.connect(DATABASE_URL, autocommit=True)
    register_vector(conn)
    stored = conn.execute("SELECT embedding_model FROM chunks LIMIT 1").fetchone()
    if stored and stored[0] != EMBEDDING_MODEL:
        conn.close()
        raise RuntimeError(f"Stored vectors came from {stored[0]}, but questions use {EMBEDDING_MODEL}.")
    return conn


def search(
    conn: psycopg.Connection,
    vector: np.ndarray,
    groups: list[str],  # no default, so no caller can forget it
    k: int = TOP_K,
    metric: str = "cosine",
    exact: bool = True,  # about 14 ms for 8,500 chunks, so HNSW is opt-in for now
    ef_search: int = EF_SEARCH,
) -> SearchResult:
    sql = SEARCH_SQL.format(op=METRICS[metric])
    params = {"vector": vector, "groups": groups, "k": k}
    with conn.transaction():
        configure(conn, exact, ef_search)
        plan = "\n".join(line for (line,) in conn.execute("EXPLAIN " + sql, params))
        started = time.perf_counter()
        # prepare=False: a prepared query can keep an old plan, and so ignore the settings above.
        rows = conn.execute(sql, params, prepare=False).fetchall()
        elapsed = (time.perf_counter() - started) * 1000
    return SearchResult([Hit(*row) for row in rows], "chunks_embedding_hnsw" in plan, elapsed)


def keyword_search(
    conn: psycopg.Connection, question: str, vector: np.ndarray, groups: list[str], k: int = TOP_K
) -> SearchResult:
    """Chunks that share words with the question. The vector only fills in each hit's distance."""
    started = time.perf_counter()
    rows = conn.execute(KEYWORD_SQL, {"question": question, "vector": vector, "groups": groups, "k": k}).fetchall()
    return SearchResult([Hit(*row) for row in rows], False, (time.perf_counter() - started) * 1000)


def neighbors(
    conn: psycopg.Connection, vector: np.ndarray, groups: list[str], hits: list[Hit], distance: int = NEIGHBORS
) -> list[Hit]:
    """The chunks right before and after each hit in the same section, without the hits themselves."""
    params = {"vector": vector, "groups": groups, "ids": [h.chunk_id for h in hits], "distance": distance}
    return [Hit(*row) for row in conn.execute(NEIGHBOR_SQL, params)]


def configure(conn: psycopg.Connection, exact: bool, ef_search: int) -> None:
    """Planner settings for the current transaction only.

    Turning index scans off forces exact search: compare with every row, then sort.
    Otherwise Postgres picks whichever plan it estimates to be cheaper.
    """
    if exact:
        conn.execute("SET LOCAL enable_indexscan = off")
        conn.execute("SET LOCAL enable_seqscan = on")
    else:
        conn.execute("SELECT set_config('hnsw.ef_search', %s, true)", (str(ef_search),))
        # HNSW walks the graph first and applies WHERE to what it found, so a filter can leave too few.
        # This makes it keep walking until it has enough allowed chunks.
        conn.execute("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
