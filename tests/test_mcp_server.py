"""Calls the tools through a real MCP client, in memory. The API is faked."""

import asyncio

from mcp import Client

from knowledge import mcp_server
from knowledge.catalogs import ALL_CATALOGS

HIT = {"section_path": "Expenses > Hotels", "catalog": "company", "source_uri": "expenses.md", "text": "Up to $300.", "legacy": False}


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
        "Expenses > Hotels\nCatalog: company\nFile: expenses.md\n\nUp to $300.",
    )


def test_ask_says_when_there_is_no_answer_and_lists_only_cited_sources(monkeypatch):
    answer = {"answered": False, "text": "Not covered [2].", "citations": [2]}
    hits = [HIT, HIT | {"source_uri": "second.md"}]
    monkeypatch.setattr(mcp_server, "post", lambda path, body: {"answer": answer, "search": {"hits": hits}})
    _, text = call("ask_knowledge", question="Hotel limit?")
    assert text.startswith("NO ANSWER FOUND")
    assert "[2] Expenses > Hotels\nCatalog: company\nFile: second.md" in text
    assert "expenses.md" not in text


def test_a_stopped_api_gives_the_agent_a_message_it_can_act_on(monkeypatch):
    monkeypatch.setattr(mcp_server, "API_URL", "http://127.0.0.1:1")
    is_error, text = call("search_knowledge", question="Hotel limit?")
    assert is_error and "uv run uvicorn knowledge.api:app" in text


def test_an_agent_can_pick_the_catalog_but_not_the_user(monkeypatch):
    sent = []
    monkeypatch.setattr(mcp_server, "post", lambda path, body: sent.append(body) or {"hits": [HIT]})
    call("search_knowledge", question="Hotel limit?", catalogs=["company"])
    call("search_knowledge", question="Hotel limit?")
    assert [body["catalogs"] for body in sent] == [["company"], ALL_CATALOGS]
    assert call("search_knowledge", question="Hotel limit?", catalogs=["secrets"])[0]  # an error

    async def parameters():
        async with Client(mcp_server.mcp) as client:
            return {tool.name: set(tool.input_schema["properties"]) for tool in (await client.list_tools()).tools}

    assert asyncio.run(parameters()) == {
        "search_knowledge": {"question", "k", "catalogs"},
        "ask_knowledge": {"question", "catalogs"},
        "read_concept": {"catalog", "path"},  # no user here either
    }


def test_search_labels_a_concept_with_its_replacement_and_source(monkeypatch):
    concept = {"type": "RFC", "status": "deprecated", "superseded_by": {"path": "new.md", "title": "TLS 1.3"},
               "sources": [{"title": "RFC 5246", "resource": "https://example.org/rfc5246"}]}
    monkeypatch.setattr(mcp_server, "post", lambda path, body: {"hits": [{**HIT, "concept": concept}]})
    text = call("search_knowledge", question="TLS?")[1]
    assert "Type: RFC\nDEPRECATED: replaced by TLS 1.3 (new.md)\nOriginal source: RFC 5246 <https://example.org/rfc5246>" in text


def test_read_concept_lists_the_links_to_follow(monkeypatch):
    concept = {"catalog": "spaceflight-mishaps", "path": "challenger.md", "title": "Challenger", "text": "Lost in 1986.",
               "concept": {"type": "Mission", "description": "", "status": "stable", "sources": []},
               "links": [{"path": "fix.md", "title": "Joint redesign", "description": "Third O-ring."},
                         {"path": "crew.md", "title": "Crew", "description": ""}]}
    monkeypatch.setattr(mcp_server, "get", lambda endpoint, **params: concept)
    error, text = call("read_concept", catalog="spaceflight-mishaps", path="challenger.md")
    assert not error
    assert text.endswith("Lost in 1986.\n\nLinks:\n- fix.md: Joint redesign. Third O-ring.\n- crew.md: Crew")


def test_each_request_names_the_current_user_and_caller(monkeypatch):
    """eval/leakage.py switches users between requests, so the headers can't be fixed at import."""
    sent = []
    monkeypatch.setattr(mcp_server.httpx2, "request", lambda method, url, headers, **_: sent.append(headers)
                        or mcp_server.httpx2.Response(200, json={"hits": []}))
    for user in ("employee", "executive"):
        monkeypatch.setattr(mcp_server, "KNOWLEDGE_USER", user)
        monkeypatch.setattr(mcp_server, "CALLER", "eval")
        mcp_server.post("/search", {})
    assert sent == [{"X-User": "employee", "X-Caller": "eval"}, {"X-User": "executive", "X-Caller": "eval"}]
