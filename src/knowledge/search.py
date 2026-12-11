"""The two searches: by meaning (vectors) and by word (full text). retrieve.py combines them."""

import time
from dataclasses import dataclass, field

import numpy as np
import psycopg

from knowledge.catalogs import ALL_CATALOGS
from knowledge.config import EF_SEARCH, EXACT_SEARCH, NEIGHBORS, TOP_K

# pgvector's distance operators. Smaller always means closer.
METRICS = {
    "cosine": "<=>",  # 1 - cosine similarity: compares direction only
    "l2": "<->",  # straight-line distance
    "inner_product": "<#>",  # the negative inner product, so that smaller is still closer
}

# The columns of a Hit, in the order of its fields. c is the chunk, d its document.
def hit_columns(distance: str) -> str:
    return f"""c.id, {distance}, c.catalog, d.source_uri, d.title, d.doc_type, c.section_path, c.text,
           (c.metadata->>'legacy')::boolean, c.metadata->'concept', c.access_groups"""


# The inner query finds the neighbors. Joining afterwards keeps it simple enough to use the index.
# && means "have a group in common". It sits next to LIMIT on purpose: filtering the finished top 10
# in Python would return fewer than 10, and one forgotten filter would leak.
# The catalog filter only narrows what is searched. It's joined with AND, so it can never add a chunk
# that the groups hide.
SEARCH_SQL = f"""
    SELECT {hit_columns("c.distance")}
    FROM (SELECT *, embedding {{op}} %(vector)s AS distance
          FROM chunks WHERE access_groups && %(groups)s AND catalog = ANY(%(catalogs)s)
          ORDER BY embedding {{op}} %(vector)s LIMIT %(k)s) c
    JOIN documents d ON d.id = c.document_id
    ORDER BY c.distance, c.id
"""

# plainto_tsquery joins the words with & (all of them must match), which finds nothing for most
# full questions. Swapping in | matches any word, and ts_rank puts chunks with more of them first.
# Unlike BM25, ts_rank doesn't know that "2703" is a rarer word than "order".
KEYWORD_SQL = f"""
    WITH q AS (SELECT replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery AS words)
    SELECT {hit_columns("c.embedding <=> %(vector)s")}
    FROM q, chunks c JOIN documents d ON d.id = c.document_id
    WHERE c.tsv @@ q.words AND c.access_groups && %(groups)s AND c.catalog = ANY(%(catalogs)s)
    ORDER BY ts_rank(c.tsv, q.words) DESC, c.id
    LIMIT %(k)s
"""

# A long section is split into several chunks, and a rule can sit in a half that doesn't look like
# the question. The same filters apply here: this is one more way to reach a chunk.
# f is a chunk that was found, c a neighbor of it.
NEIGHBOR_SQL = f"""
    SELECT DISTINCT {hit_columns("c.embedding <=> %(vector)s")}, true
    FROM chunks f
    JOIN chunks c ON c.document_id = f.document_id AND c.section_path = f.section_path
                 AND abs(c.chunk_index - f.chunk_index) <= %(distance)s
    JOIN documents d ON d.id = c.document_id
    WHERE f.id = ANY(%(ids)s) AND c.id <> ALL(%(ids)s)
      AND c.access_groups && %(groups)s AND c.catalog = ANY(%(catalogs)s)
    ORDER BY c.id
"""


@dataclass
class Hit:
    chunk_id: int
    distance: float  # to the wording that found it, so not comparable between rewrites
    catalog: str
    source_uri: str  # only unique within its catalog
    title: str
    doc_type: str  # markdown, html, or pdf
    section_path: str
    text: str
    legacy: bool
    # For an OKF concept: its type, status, replacement if it was superseded, and original sources. None otherwise.
    concept: dict | None = None
    access_groups: list[str] = field(default_factory=list)
    neighbor: bool = False  # not found by the search, but next to a chunk that was


@dataclass
class SearchResult:
    hits: list[Hit]
    used_index: bool  # what Postgres really did, which may not be what was asked for
    milliseconds: float  # database time only, without embedding the question
    rewrites: list[str] = field(default_factory=list)  # other wordings that were searched too
    claude_ms: float = 0  # time spent rewriting and reranking


def search(
    conn: psycopg.Connection,
    vector: np.ndarray,
    groups: list[str],  # no default, so no caller can forget it
    k: int = TOP_K,
    metric: str = "cosine",
    exact: bool | None = None,  # None: EXACT_SEARCH
    ef_search: int | None = None,  # None: EF_SEARCH
    *,  # by name only, here and below: groups is a list of strings too, and swapping the two would be easy
    catalogs: list[str] = ALL_CATALOGS,
) -> SearchResult:
    exact = EXACT_SEARCH if exact is None else exact
    ef_search = EF_SEARCH if ef_search is None else ef_search
    sql = SEARCH_SQL.format(op=METRICS[metric])
    params = {"vector": vector, "groups": groups, "catalogs": catalogs, "k": k}
    with conn.transaction():
        configure(conn, exact, ef_search)
        # Exact search turns index scans off, so only a request for HNSW needs to ask Postgres what it did.
        used_index = not exact and "chunks_embedding_hnsw" in "".join(r for (r,) in conn.execute("EXPLAIN " + sql, params))
        started = time.perf_counter()
        # prepare=False: a prepared query can keep an old plan, and so ignore the settings above.
        rows = conn.execute(sql, params, prepare=False).fetchall()
        elapsed = (time.perf_counter() - started) * 1000
    return SearchResult([Hit(*row) for row in rows], used_index, elapsed)


def keyword_search(
    conn: psycopg.Connection,
    question: str,
    vector: np.ndarray,
    groups: list[str],
    k: int = TOP_K,
    *,
    catalogs: list[str] = ALL_CATALOGS,
) -> SearchResult:
    """Chunks that share words with the question. The vector only fills in each hit's distance."""
    started = time.perf_counter()
    params = {"question": question, "vector": vector, "groups": groups, "catalogs": catalogs, "k": k}
    rows = conn.execute(KEYWORD_SQL, params).fetchall()
    return SearchResult([Hit(*row) for row in rows], False, (time.perf_counter() - started) * 1000)


def neighbors(
    conn: psycopg.Connection,
    vector: np.ndarray,
    groups: list[str],
    hits: list[Hit],
    distance: int = NEIGHBORS,
    *,
    catalogs: list[str] = ALL_CATALOGS,
) -> list[Hit]:
    """The chunks right before and after each hit in the same section, without the hits themselves."""
    ids = [h.chunk_id for h in hits]
    params = {"vector": vector, "groups": groups, "catalogs": catalogs, "ids": ids, "distance": distance}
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
