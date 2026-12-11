"""One question, start to finish. The API, the CLI, and the evals all go through here, so none can skip a step.

    with logged(conn, user, caller, question, mode, catalogs) as entry:   # writes the query log, even on failure
        found = find(conn, question, groups, mode, catalogs=catalogs, with_neighbors=True, entry=entry)
        result = answer_from(question, found.result.hits, catalogs=catalogs, entry=entry)
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import numpy as np
import psycopg

from knowledge.answer import Answer, answer
from knowledge.catalogs import ALL_CATALOGS
from knowledge.claude import ServiceError
from knowledge.config import TOP_K
from knowledge.embed import embed_query
from knowledge.query_log import log_query
from knowledge.retrieve import retrieve
from knowledge.search import SearchResult, neighbors
from knowledge.usage import track


@dataclass
class Found:
    result: SearchResult
    vector: np.ndarray  # the question's, for the map and for comparing with exact search
    embed_ms: float


def find(
    conn: psycopg.Connection,
    question: str,
    groups: list[str],
    mode: str,
    k: int = TOP_K,
    *,
    catalogs: list[str] = ALL_CATALOGS,
    with_neighbors: bool = False,  # answers get the chunks next to each hit; a plain search doesn't
    entry: dict | None = None,  # a query log entry from logged(), to fill in
    **vector_options,  # metric, exact, ef_search: only for vector mode
) -> Found:
    started = time.perf_counter()
    vector = embed_query(question)
    embed_ms = (time.perf_counter() - started) * 1000
    result = retrieve(conn, question, vector, mode, groups, k, catalogs=catalogs, **vector_options)
    if with_neighbors:
        result.hits += neighbors(conn, vector, groups, result.hits, catalogs=catalogs)
    if entry is not None:
        entry |= dict(found=result, search_ms=(time.perf_counter() - started) * 1000)
    return Found(result, vector, embed_ms)


def answer_from(
    question: str, hits, *, catalogs: list[str] = ALL_CATALOGS, entry: dict | None = None, **answer_options
) -> Answer:
    started = time.perf_counter()
    result = answer(question, hits, catalogs=catalogs, **answer_options)
    if entry is not None:
        entry |= dict(answer=result, answer_ms=(time.perf_counter() - started) * 1000)
    return result


@contextmanager
def logged(
    conn: psycopg.Connection, username: str, caller: str, question: str, mode: str, catalogs: list[str]
) -> Iterator[dict]:
    """Ties every Claude call inside to one trace, and logs the question with whatever the block filled in.

    A ServiceError is logged and raised again, for the caller to show. Any other error is a bug, and isn't logged.
    """
    with track(caller) as trace:
        entry = dict(trace=trace, username=username, caller=caller, question=question, mode=mode, catalogs=catalogs)
        try:
            yield entry
        except ServiceError as error:
            log_query(conn, **entry, error=str(error))
            raise
        log_query(conn, **entry)
