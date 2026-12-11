"""One row per question, so any answer can be traced back to what produced it.

The log holds answers written from restricted chunks, so it is as sensitive as the most
restricted document. That's why no API endpoint serves it: read it with scripts/show_log.py.
"""

from uuid import UUID

import psycopg

from knowledge.answer import Answer
from knowledge.search import SearchResult


def log_query(
    conn: psycopg.Connection,
    trace: UUID,
    username: str,
    caller: str,
    question: str,
    mode: str,
    catalogs: list[str],
    found: SearchResult | None = None,
    search_ms: float | None = None,
    answer: Answer | None = None,
    answer_ms: float | None = None,
    error: str | None = None,
) -> None:
    conn.execute(
        """INSERT INTO query_log (trace, username, caller, question, mode, catalogs, rewrites, chunk_ids, search_ms,
                                  answered, answer, citations, answer_ms, cost_usd, error)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                   (SELECT coalesce(sum(cost_usd), 0) FROM llm_calls WHERE trace = %s), %s)""",
        (
            trace, username, caller, question, mode, catalogs,
            found.rewrites if found else [],
            [h.chunk_id for h in found.hits] if found else [],
            search_ms,
            answer.answered if answer else None,
            answer.text if answer else None,
            answer.citations if answer else [],
            answer_ms,
            trace,
            error,
        ),
    )  # fmt: skip
