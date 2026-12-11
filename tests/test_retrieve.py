"""Fusion, rewriting, and reranking with hand-made hits, and what the prompts say about catalogs. No database and no API calls."""

import pytest
from conftest import claude_saying

from knowledge.answer import Draft, answer
from knowledge.catalogs import CATALOGS, Catalog
from knowledge.rerank import Ranking, rerank
from knowledge.retrieve import fuse
from knowledge.rewrite import Queries, rewrite
from knowledge.search import Hit


def hit(n):
    return Hit(n, 0.1, "company", "a.md", "A", "markdown", "A", f"text {n}", False)


def test_a_chunk_in_both_lists_beats_the_top_of_either():
    fused = fuse([hit(1), hit(2)], [hit(3), hit(2)])
    assert [h.chunk_id for h in fused] == [2, 1, 3]


def test_rerank_drops_bad_numbers_and_fills_up_from_the_old_order():
    best = rerank("q", [hit(10), hit(20), hit(30)], 2, claude_saying(Ranking(best=[3, 3, 99]).model_dump_json()))
    assert [h.chunk_id for h in best] == [30, 10]


def test_rewrite_keeps_only_the_queries_it_asked_for():
    queries = rewrite("q", claude_saying(Queries(queries=["a", " ", "b", "c"]).model_dump_json()))
    assert queries == ["a", "b"]


@pytest.mark.parametrize(
    "ask, reply",
    [
        (lambda client, **chosen: rewrite("q", client, **chosen), Queries(queries=["a"])),
        (lambda client, **chosen: rerank("q", [hit(1)], 1, client, **chosen), Ranking(best=[1])),
        (lambda client, **chosen: answer("q", [hit(1)], client, **chosen), Draft(answered=True, answer="Yes [1].")),
    ],
)
def test_prompts_describe_only_the_catalogs_that_are_searched(monkeypatch, tmp_path, ask, reply):
    monkeypatch.setitem(CATALOGS, "fruit", Catalog("fruit", "All about apples.", tmp_path))
    client, sent = claude_saying(reply.model_dump_json()), []
    respond = client.messages.create
    client.messages.create = lambda **request: sent.append(request["system"]) or respond(**request)
    ask(client, catalogs=["fruit"])
    ask(client, catalogs=["company", "fruit"])
    assert "- fruit: All about apples." in sent[0] and "- company:" not in sent[0]
    assert "- fruit: All about apples." in sent[1] and "- company:" in sent[1]
