"""Records the tokens and cost of every call to Claude and Voyage, in the llm_calls table."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

from knowledge.config import DATABASE_URL, MONTHLY_BUDGET, PRICES

# Who the current calls are for. A context variable saves passing this through every search function.
# Code that never calls track() is still recorded, as "script".
_current: ContextVar[tuple[str, str | None, UUID | None]] = ContextVar("current", default=("script", None, None))


@contextmanager
def track(caller: str, run: str | None = None) -> Iterator[UUID]:
    """Ties the calls made inside the block to one question."""
    trace = uuid4()
    token = _current.set((caller, run, trace))
    try:
        yield trace
    finally:
        _current.reset(token)


def cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """In US dollars. We don't use prompt caching; scripts/check_usage.py warns if cached tokens turn up."""
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def record(purpose: str, model: str, effort: str, milliseconds: float, response: Any = None, error: str | None = None) -> None:
    used = response.usage if response else None
    tokens_in, tokens_out = (used.input_tokens, used.output_tokens) if used else (0, 0)
    details = used.output_tokens_details if used else None
    row = {
        "purpose": purpose, "model": model, "effort": effort,
        "input_tokens": tokens_in,
        "cache_write_tokens": used.cache_creation_input_tokens or 0 if used else 0,
        "cache_read_tokens": used.cache_read_input_tokens or 0 if used else 0,
        "output_tokens": tokens_out,
        "thinking_tokens": details.thinking_tokens if details else 0,
        "milliseconds": milliseconds,
        "cost_usd": cost(model, tokens_in, tokens_out),
        "stop_reason": response.stop_reason if response else None,
        "message_id": response.id if response else None,
        "error": error,
    }  # fmt: skip
    _save(row)


def record_embedding(model: str, milliseconds: float, tokens: int = 0, error: str | None = None) -> None:
    """A call to Voyage. The local model costs nothing, so it isn't recorded."""
    _save({
        "purpose": "embed", "model": model, "effort": "", "input_tokens": tokens, "cache_write_tokens": 0,
        "cache_read_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "milliseconds": milliseconds,
        "cost_usd": cost(model, tokens, 0), "error": error,
    })  # fmt: skip


def _save(row: dict) -> None:
    caller, run, trace = _current.get()
    row = {"trace": trace, "caller": caller, "run": run, **row}
    # Its own connection, so the row is saved whatever happens to the request it belongs to.
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute(
            f"INSERT INTO llm_calls ({', '.join(row)}) VALUES ({', '.join(f'%({name})s' for name in row)})", row
        )


def calls(conn: psycopg.Connection, trace: UUID) -> list[dict]:
    """The calls made for one question, in order."""
    return conn.cursor(row_factory=dict_row).execute(
        """SELECT purpose, model, input_tokens, output_tokens, milliseconds, cost_usd::float AS cost
           FROM llm_calls WHERE trace = %s ORDER BY id""",
        (trace,),
    ).fetchall()


# Days and months are in UTC, like in the Claude Console, so the two can be compared.
_UTC = "(called_at AT TIME ZONE 'UTC')"
_MONTH = f"FROM llm_calls WHERE to_char({_UTC}, 'YYYY-MM') = %(month)s"
_TOTALS = "count(*) AS calls, sum(input_tokens) AS input_tokens, sum(output_tokens) AS output_tokens, sum(cost_usd)::float AS cost"


def report(conn: psycopg.Connection, month: str | None = None) -> dict:
    """One month of usage ("2026-12"), by default the current one. For scripts/usage.py and the usage page."""
    cursor = conn.cursor(row_factory=dict_row)
    if not month:
        month = cursor.execute("SELECT to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM') AS month").fetchone()["month"]
    query = lambda sql: cursor.execute(sql, {"month": month}).fetchall()
    return {
        "month": month,
        "months": [r["month"] for r in query(f"SELECT DISTINCT to_char({_UTC}, 'YYYY-MM') AS month FROM llm_calls ORDER BY 1 DESC")],
        "budget": MONTHLY_BUDGET,
        **query(f"""SELECT count(*) AS calls, coalesce(sum(cost_usd), 0)::float AS cost, min(called_at) AS since,
                           count(*) FILTER (WHERE error IS NOT NULL OR purpose <> 'embed' AND stop_reason IS DISTINCT FROM 'end_turn') AS incomplete {_MONTH}""")[0],
        "by_day": query(f"SELECT {_UTC}::date AS day, model, {_TOTALS} {_MONTH} GROUP BY 1, 2 ORDER BY 1 DESC, 2"),
        # Averages per call. Calls that never got a reply would pull them down.
        "by_job": query(f"""SELECT purpose, model, effort, count(*) AS calls, avg(input_tokens)::int AS input_tokens,
                                   avg(output_tokens)::int AS output_tokens, avg(thinking_tokens)::int AS thinking_tokens,
                                   percentile_cont(0.5) WITHIN GROUP (ORDER BY milliseconds) / 1000 AS seconds,
                                   avg(cost_usd)::float AS cost
                            {_MONTH} AND error IS NULL GROUP BY 1, 2, 3 ORDER BY sum(cost_usd) DESC"""),
        "by_caller": query(f"SELECT caller, run, {_TOTALS} {_MONTH} GROUP BY 1, 2 ORDER BY sum(cost_usd) DESC"),
    }  # fmt: skip
