"""The pipeline's wiring: what each step adds to the log, and what a failure leaves behind. No database or Claude."""

from contextlib import nullcontext

import numpy as np
import pytest
from fastapi import HTTPException

from knowledge import api, pipeline
from knowledge.answer import Answer
from knowledge.claude import ServiceError
from knowledge.config import EF_SEARCH
from knowledge.search import Hit, SearchResult


def hit(chunk_id, neighbor=False):
    return Hit(chunk_id, 0.1, "company", "a.md", "A", "markdown", "A", "text", False, neighbor=neighbor)


@pytest.fixture
def steps(monkeypatch):
    """Stand-ins for each step. `seen` records what ran, `logged` what reached the query log."""
    seen, logged = [], []
    monkeypatch.setattr(pipeline, "embed_query", lambda q: np.zeros(384))

    def retrieve(conn, question, vector, mode, groups, k, *, catalogs, **options):
        seen.append(("retrieve", mode, groups, catalogs, options))
        return SearchResult([hit(1)], False, 5.0)

    monkeypatch.setattr(pipeline, "retrieve", retrieve)
    monkeypatch.setattr(pipeline, "neighbors", lambda conn, v, groups, hits, catalogs: [hit(2, neighbor=True)])
    monkeypatch.setattr(pipeline, "answer", lambda q, hits, catalogs: Answer(True, "Yes [1].", [1], [], 10, 5))
    monkeypatch.setattr(pipeline, "log_query", lambda conn, **entry: logged.append(entry))
    return seen, logged


def test_an_answered_question_is_logged_once_with_every_step(steps):
    seen, logged = steps
    with pipeline.logged(None, "employee", "cli", "q", "hybrid", ["company"]) as entry:
        found = pipeline.find(None, "q", ["everyone"], "hybrid", catalogs=["company"], with_neighbors=True, entry=entry)
        pipeline.answer_from("q", found.result.hits, catalogs=["company"], entry=entry)
    assert [h.chunk_id for h in found.result.hits] == [1, 2]
    assert seen == [("retrieve", "hybrid", ["everyone"], ["company"], {})]
    [entry] = logged
    assert entry["username"] == "employee" and entry["catalogs"] == ["company"] and entry["trace"]
    assert {"found", "search_ms", "answer", "answer_ms"} <= set(entry) and "error" not in entry


def test_a_plain_search_gets_no_neighbors(steps):
    found = pipeline.find(None, "q", ["everyone"], "hybrid")
    assert [h.chunk_id for h in found.result.hits] == [1]


def test_a_service_failure_is_logged_and_raised_again(steps, monkeypatch):
    _, logged = steps
    monkeypatch.setattr(pipeline, "answer", lambda *_, **__: (_ for _ in ()).throw(ServiceError("Claude is down.")))
    with pytest.raises(ServiceError):
        with pipeline.logged(None, "employee", "cli", "q", "hybrid", ["company"]) as entry:
            found = pipeline.find(None, "q", ["everyone"], "hybrid", entry=entry)
            pipeline.answer_from("q", found.result.hits, entry=entry)
    [entry] = logged
    assert entry["error"] == "Claude is down." and "found" in entry and "answer" not in entry


def test_a_bug_is_not_logged_as_a_service_failure(steps):
    _, logged = steps
    with pytest.raises(KeyError):
        with pipeline.logged(None, "employee", "cli", "q", "hybrid", ["company"]):
            raise KeyError("bug")
    assert logged == []


@pytest.fixture
def api_steps(steps, monkeypatch):
    monkeypatch.setattr(api, "connect", lambda: nullcontext(None))
    monkeypatch.setattr(api, "calls", lambda conn, trace: [])
    monkeypatch.setattr(api, "current_projection", lambda conn: type("P", (), {"project": lambda self, v: np.zeros(2)})())
    return steps


def test_the_api_answers_through_the_pipeline(api_steps):
    seen, logged = api_steps
    asker = api.Asker("employee", "ui", ["everyone"])
    reply = api.post_query(api.SearchRequest(question="q", mode="hybrid", catalogs=["company"]), asker)
    assert reply.answer.text == "Yes [1]." and [h.chunk_id for h in reply.search.hits] == [1, 2]
    assert logged[0]["caller"] == "ui" and logged[0]["mode"] == "hybrid"


def test_the_api_passes_lab_settings_only_in_vector_mode(api_steps):
    seen, _ = api_steps
    asker = api.Asker("employee", "ui", ["everyone"])
    api.post_search(api.SearchRequest(question="q", mode="vector", metric="l2"), asker)
    api.post_search(api.SearchRequest(question="q", mode="keyword", metric="l2"), asker)
    assert seen[0][4] == {"metric": "l2", "exact": True, "ef_search": EF_SEARCH}
    assert seen[1][4] == {}


def test_the_api_turns_a_service_failure_into_a_502_and_logs_it(api_steps, monkeypatch):
    _, logged = api_steps
    monkeypatch.setattr(pipeline, "answer", lambda *_, **__: (_ for _ in ()).throw(ServiceError("Claude is down.")))
    with pytest.raises(HTTPException) as error:
        api.post_query(api.SearchRequest(question="q"), api.Asker("employee", "ui", ["everyone"]))
    assert error.value.status_code == 502 and logged[0]["error"] == "Claude is down."
