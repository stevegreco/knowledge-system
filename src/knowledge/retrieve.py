"""Retrieval: which chunks should answer this question? Each mode after keyword adds one step.

vector   nearest by meaning
keyword  shares the most words
hybrid   both lists, fused by rank
rewrite  hybrid, for the question and for other wordings of it from a small Claude model
rerank   rewrite, then the same model picks the best from the short list

Rewriting gets more of the right passages onto the list. Reranking moves them to the top.
"""

import time
from collections import defaultdict

import numpy as np
import psycopg

from knowledge.catalogs import ALL_CATALOGS
from knowledge.config import CANDIDATES, RRF_K, TOP_K
from knowledge.embed import embed_queries
from knowledge.rerank import rerank
from knowledge.rewrite import rewrite
from knowledge.search import Hit, SearchResult, keyword_search, search

FREE_MODES = ("vector", "keyword", "hybrid")
CLAUDE_MODES = ("rewrite", "rerank")


def fuse(*rankings: list[Hit]) -> list[Hit]:
    """Reciprocal rank fusion: each list gives a chunk 1 / (RRF_K + its rank), and the sums decide.

    Only ranks count, because a cosine distance and a keyword score aren't on the same scale.
    """
    scores, hits = defaultdict(float), {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, 1):
            scores[hit.chunk_id] += 1 / (RRF_K + rank)
            hits[hit.chunk_id] = hit
    return [hits[i] for i in sorted(scores, key=lambda i: (-scores[i], i))]


def retrieve(
    conn: psycopg.Connection,
    question: str,
    vector: np.ndarray,
    mode: str,
    groups: list[str],
    k: int = TOP_K,
    *,
    catalogs: list[str] = ALL_CATALOGS,
    **vector_options,  # metric, exact, ef_search: for the vector search lab, so only in vector mode
) -> SearchResult:
    """`groups` are the asker's. Only chunks they may see are searched, so no later step can leak one.

    `catalogs` are the asker's choice. They narrow the search, and never widen what the groups allow.
    """
    if mode == "vector":
        return search(conn, vector, groups, k, catalogs=catalogs, **vector_options)
    if mode == "keyword":
        return keyword_search(conn, question, vector, groups, k, catalogs=catalogs)

    started = time.perf_counter()
    rewrites = rewrite(question, catalogs=catalogs) if mode in CLAUDE_MODES else []
    claude_ms = (time.perf_counter() - started) * 1000

    depth = max(k, CANDIDATES)
    results = []
    vectors = [vector, *(embed_queries(rewrites) if rewrites else [])]
    for text, v in zip([question, *rewrites], vectors):
        results.append(search(conn, v, groups, depth, catalogs=catalogs))
        results.append(keyword_search(conn, text, v, groups, depth, catalogs=catalogs))
    hits = fuse(*(r.hits for r in results))[:depth]

    if mode == "rerank":
        started = time.perf_counter()
        hits = rerank(question, hits, k, catalogs=catalogs)
        claude_ms += (time.perf_counter() - started) * 1000
    return SearchResult(hits[:k], False, sum(r.milliseconds for r in results), rewrites, claude_ms)
