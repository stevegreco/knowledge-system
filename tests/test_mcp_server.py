"""Calls the tools through a real MCP client, in memory. The API is faked."""

import asyncio

from mcp import Client

from knowledge import mcp_server

HIT = {"section_path": "Expenses > Hotels", "source_uri": "expenses.md", "text": "Up to $300.", "legacy": False}


def call(tool: str, **arguments):
    async def run():
        async with Client(mcp_server.mcp) as client:
            return await client.call_tool(tool, arguments)

    result = asyncio.run(run())
    return result.is_error, result.content[0].text


def test_search_returns_passages_with_their_source(monkeypatch):
    monkeypatch.setattr(mcp_server, "post", lambda path, body: {"hits": [HIT]})
    assert call("search_knowledge", question="Hotel limit?") == (
        False,
        "Expenses > Hotels\nFile: expenses.md\n\nUp to $300.",
    )


def test_ask_says_when_there_is_no_answer_and_lists_only_cited_sources(monkeypatch):
    answer = {"answered": False, "text": "Not covered [2].", "citations": [2]}
    hits = [HIT, HIT | {"source_uri": "second.md"}]
    monkeypatch.setattr(mcp_server, "post", lambda path, body: {"answer": answer, "search": {"hits": hits}})
    _, text = call("ask_knowledge", question="Hotel limit?")
    assert text.startswith("NO ANSWER FOUND")
    assert "[2] Expenses > Hotels\nFile: second.md" in text
    assert "expenses.md" not in text


def test_a_stopped_api_gives_the_agent_a_message_it_can_act_on(monkeypatch):
    monkeypatch.setattr(mcp_server, "API_URL", "http://127.0.0.1:1")
    is_error, text = call("search_knowledge", question="Hotel limit?")
    assert is_error and "uv run uvicorn knowledge.api:app" in text
