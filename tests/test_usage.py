"""Recording what Claude used, in a throwaway schema. No API calls."""

import anthropic
import httpx2
import psycopg
import pytest
from conftest import claude_saying

from knowledge import usage
from knowledge.answer import answer
from knowledge.claude import ServiceError
from knowledge.config import DATABASE_URL, SCHEMA_SQL
from knowledge.query_log import log_query

real_record, real_record_embedding = usage.record, usage.record_embedding


@pytest.fixture
def conn(recorded, monkeypatch):
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS test_usage CASCADE")
        conn.execute("CREATE SCHEMA test_usage")
        conn.execute("SET search_path TO test_usage, public")
        conn.execute(SCHEMA_SQL)
        monkeypatch.setattr(usage, "record", real_record)
        monkeypatch.setattr(usage, "DATABASE_URL", DATABASE_URL + "?options=-csearch_path%3Dtest_usage,public")
        yield conn
        conn.execute("DROP SCHEMA test_usage CASCADE")


def test_a_call_is_recorded_with_its_tokens_and_cost(conn):
    with usage.track("eval", "my-run") as trace:
        answer("q", [], claude_saying('{"answered": true, "answer": "Yes."}'), model="claude-sonnet-5-5")
        log_query(conn, trace, "employee", "eval", "q", "hybrid", ["company"])
    columns = "trace, caller, run, purpose, model, input_tokens, output_tokens, thinking_tokens, cost_usd"
    assert conn.execute(f"SELECT {columns} FROM llm_calls").fetchall() == [
        (trace, "eval", "my-run", "answer", "claude-sonnet-5-5", 1_000_000, 100_000, 40_000, 3)  # $2 in, $1 out
    ]
    assert conn.execute("SELECT cost_usd, catalogs FROM query_log").fetchone() == (3, ["company"])


def test_a_question_gets_only_its_own_calls(conn):
    for model in ("claude-opus-5-5", "claude-sonnet-5-5"):
        with usage.track("ui") as trace:
            answer("q", [], claude_saying('{"answered": true, "answer": "Yes."}'), model=model)
    [call] = usage.calls(conn, trace)
    assert (call["purpose"], call["model"], call["input_tokens"], call["cost"]) == ("answer", "claude-sonnet-5-5", 1_000_000, 3)


def test_the_report_adds_up_one_month(conn):
    for run in ("a", "a", "b"):
        with usage.track("eval", run):
            answer("q", [], claude_saying('{"answered": true, "answer": "Yes."}'), model="claude-sonnet-5-5")
    # 12:30 AM on December 1 in Berlin is still November in UTC.
    conn.execute("UPDATE llm_calls SET called_at = '2026-12-01 00:30+01' WHERE run = 'b'")
    conn.execute("UPDATE llm_calls SET called_at = '2026-12-01 12:00+00' WHERE run = 'a'")
    december = usage.report(conn, "2026-12")
    assert (december["calls"], december["cost"], december["incomplete"]) == (2, 6, 0)
    assert december["months"] == ["2026-12", "2026-11"]
    assert [(c["run"], c["calls"], c["input_tokens"]) for c in december["by_caller"]] == [("a", 2, 2_000_000)]
    assert usage.report(conn, "2026-11")["calls"] == 1
    assert usage.report(conn, "2025-01")["calls"] == 0


def test_a_reply_that_was_cut_off_still_counts(conn):
    with pytest.raises(ServiceError, match="max_tokens"):
        answer("q", [], claude_saying('{"answered": true, "ans', "max_tokens"), model="claude-opus-5-5")
    assert conn.execute("SELECT caller, stop_reason, cost_usd FROM llm_calls").fetchall() == [("script", "max_tokens", 6)]


def test_a_call_that_never_got_a_reply_costs_nothing(conn):
    def fail(**_):
        raise anthropic.APIConnectionError(request=httpx2.Request("POST", "http://test"))

    client = claude_saying("")
    client.messages.create = fail
    with pytest.raises(ServiceError, match="reached"):
        answer("q", [], client)
    assert conn.execute("SELECT error, cost_usd FROM llm_calls").fetchall() == [("APIConnectionError", 0)]


def test_a_voyage_call_is_counted_but_is_not_incomplete(conn, monkeypatch):
    monkeypatch.setattr(usage, "record_embedding", real_record_embedding)
    with usage.track("ui") as trace:
        usage.record_embedding("voyage-4-large", 200, 1_000_000)
        usage.record_embedding("voyage-4-large", 100, error="HTTP 429")
    assert [(c["purpose"], c["cost"]) for c in usage.calls(conn, trace)] == [("embed", 0.12), ("embed", 0)]
    r = usage.report(conn)
    assert (r["calls"], r["incomplete"], r["cost"]) == (2, 1, 0.12)
