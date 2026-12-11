"""The Voyage request and reply, without calling Voyage."""

import httpx2
import numpy as np
import pytest

from knowledge import embed
from knowledge.claude import ServiceError


@pytest.fixture
def requests(monkeypatch):
    """Switches to Voyage. Each text gets its own length as its vector, so the order can be checked."""
    sent = []

    def post(url, json, **_):
        sent.append(json)
        data = [{"embedding": [len(text)]} for text in json["input"]]
        return httpx2.Response(200, json={"data": data, "usage": {"total_tokens": 7}})

    monkeypatch.setattr(embed, "VOYAGE", True)
    monkeypatch.setattr(embed.httpx2, "post", post)
    return sent


def test_batches_keep_their_order_and_every_call_is_recorded(requests, recorded):
    texts = ["x" * n for n in range(1, embed.VOYAGE_BATCH + 2)]
    assert np.array_equal(embed.embed_passages(texts)[:, 0], range(1, embed.VOYAGE_BATCH + 2))
    assert [len(r["input"]) for r in requests] == [embed.VOYAGE_BATCH, 1]
    assert {r["input_type"] for r in requests} == {"document"}
    assert [args[2] for args, _ in recorded] == [7, 7]


def test_a_question_is_sent_as_a_query_without_the_bge_prefix(requests):
    assert embed.embed_query("Why?").tolist() == [4]
    assert (requests[0]["input"], requests[0]["input_type"]) == (["Why?"], "query")


def test_a_refusal_is_recorded_and_fit_to_show(requests, recorded, monkeypatch):
    monkeypatch.setattr(embed.httpx2, "post", lambda *_, **__: httpx2.Response(429, text="Slow down."))
    with pytest.raises(ServiceError, match="429.*Slow down"):
        embed.embed_query("Why?")
    assert recorded[0][1] == {"error": "HTTP 429"}
