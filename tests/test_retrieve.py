"""Fusion, rewriting, and reranking with hand-made hits. No database and no API calls."""

from conftest import claude_saying

from knowledge.rerank import Ranking, rerank
from knowledge.retrieve import fuse
from knowledge.rewrite import Queries, rewrite
from knowledge.search import Hit


def hit(n):
    return Hit(n, 0.1, "a.md", "A", "markdown", "A", f"text {n}", False)


def test_a_chunk_in_both_lists_beats_the_top_of_either():
    fused = fuse([hit(1), hit(2)], [hit(3), hit(2)])
    assert [h.chunk_id for h in fused] == [2, 1, 3]


def test_rerank_drops_bad_numbers_and_fills_up_from_the_old_order():
    best = rerank("q", [hit(10), hit(20), hit(30)], 2, claude_saying(Ranking(best=[3, 3, 99]).model_dump_json()))
    assert [h.chunk_id for h in best] == [30, 10]


def test_rewrite_keeps_only_the_queries_it_asked_for():
    queries = rewrite("q", claude_saying(Queries(queries=["a", " ", "b", "c"]).model_dump_json()))
    assert queries == ["a", "b"]
