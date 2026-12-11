import os
from types import SimpleNamespace

# Before anything imports the settings: the tests use the local model, whatever .env says, so they never call Voyage.
os.environ |= {"EMBEDDING_MODEL": "BAAI/bge-small-en-v1.5", "EMBEDDING_DIMENSIONS": "384"}

import pytest

from knowledge import usage


@pytest.fixture(autouse=True)
def recorded(monkeypatch):
    """Keeps made-up calls out of the real llm_calls table. Tests can inspect them here instead."""
    calls = []
    monkeypatch.setattr(usage, "record", lambda *args, **kwargs: calls.append((args, kwargs)))
    monkeypatch.setattr(usage, "record_embedding", lambda *args, **kwargs: calls.append((args, kwargs)))
    return calls


def claude_saying(text, stop_reason="end_turn"):
    """A stand-in for the Claude client. `text` is the raw reply."""
    response = SimpleNamespace(
        id="msg_test",
        content=[SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        usage=SimpleNamespace(
            input_tokens=1_000_000, output_tokens=100_000, cache_creation_input_tokens=0, cache_read_input_tokens=None,
            output_tokens_details=SimpleNamespace(thinking_tokens=40_000),
        ),
    )  # fmt: skip
    return SimpleNamespace(messages=SimpleNamespace(create=lambda **_: response))
