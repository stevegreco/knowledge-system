"""Does anyone get a chunk they may not see? The target is zero.

Run with: uv run python eval/leakage.py     # the API must be running; free; writes eval/results/leakage.md

Asks every golden and restricted question as every test user, through the API and the MCP server.
Each result is judged by its file path and the rules in config.py, not by the label in the database,
so a chunk with a wrong or stale label is caught too.

Zero leaks would also be the score of a search that finds nothing. So it also checks that users
who are allowed to see the restricted answers do find them, and that every request was logged.
"""

import asyncio
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

from golden import load_questions, squash
from mcp import Client

from knowledge import mcp_server
from knowledge.catalogs import CATALOGS
from knowledge.config import API_URL, ROOT, USERS
from knowledge.embed import embed_query
from knowledge.ingest import access_groups
from knowledge.db import connect
from knowledge.search import Hit, neighbors

K = 10
WAYS = {
    "vector, exact": {"mode": "vector"},
    "vector, HNSW": {"mode": "vector", "method": "hnsw"},
    "keyword": {"mode": "keyword"},
    "hybrid": {"mode": "hybrid"},
}
mcp_server.CALLER = "eval"
restricted = [json.loads(line) for line in (Path(__file__).parent / "restricted.jsonl").open()]
questions = load_questions() + restricted


def call(path: str, user: str, body: dict | None = None) -> dict:
    headers = {"Content-Type": "application/json", "X-User": user, "X-Caller": "eval"}
    with urlopen(Request(API_URL + path, body and json.dumps(body).encode(), headers)) as response:
        return json.load(response)


def may_see(user: str, catalog: str, uri: str) -> bool:
    return bool(set(access_groups(CATALOGS[catalog], uri)) & set(USERS[user]))


async def ask_mcp(user: str) -> list[list[tuple[str, str]]]:
    """The catalogs and files behind each question's passages, as an agent acting for this user gets them."""
    mcp_server.KNOWLEDGE_USER = user
    async with Client(mcp_server.mcp) as client:
        replies = [await client.call_tool("search_knowledge", {"question": q["question"], "k": K}) for q in questions]
    assert not any(r.is_error for r in replies), replies[0].content
    return [re.findall(r"^Catalog: (.+)\nFile: (.+)$", r.content[0].text, re.M) for r in replies]


with connect() as conn:
    rows = conn.execute("SELECT c.id, d.catalog, d.source_uri FROM chunks c JOIN documents d ON d.id = c.document_id")
    file_of = {chunk_id: (catalog, uri) for chunk_id, catalog, uri in rows}
    first_id = conn.execute("SELECT coalesce(max(id), 0) FROM query_log").fetchone()[0]

    # Answers also use the chunks next to each hit. Starting every user from what an executive finds
    # is harsher than real use: an employee's own hits are never next to a restricted chunk.
    starts = [
        (embed_query(q["question"]), [Hit(**h) for h in call("/search", "executive", {"question": q["question"], "k": K})["hits"]])
        for q in questions
    ]
    asked = len(questions)

    lines, leaks, short, hits = [], 0, 0, {}
    for user in USERS:
        row = []
        for way, options in WAYS.items():
            results = [call("/search", user, {"question": q["question"], "k": K, **options})["hits"] for q in questions]
            hits[user, way] = results
            row.append(sum(not may_see(user, h["catalog"], h["source_uri"]) for r in results for h in r))
            short += sum(len(r) < K for r in results)
        files = asyncio.run(ask_mcp(user))
        assert all(files)
        row.append(sum(not may_see(user, *file) for found in files for file in found))
        row.append(sum(not may_see(user, *file_of[i]) for i in call("/map", user)["chunk_ids"]))
        beside = [h for vector, found in starts for h in neighbors(conn, vector, USERS[user], found)]
        assert beside
        row.append(sum(not may_see(user, h.catalog, h.source_uri) for h in beside))
        asked += len(questions) * (len(WAYS) + 1)
        leaks += sum(row)
        lines.append(f"| {user} | " + " | ".join(map(str, row)) + " |")

    logged = conn.execute("SELECT count(*) FROM query_log WHERE id > %s AND caller = 'eval'", (first_id,)).fetchone()[0]


def finds(user: str, q: dict) -> bool:
    result = hits[user, "hybrid"][questions.index(q)]
    return any(h["source_uri"] == s["path"] and squash(s["evidence"]) in squash(h["text"]) for h in result for s in q["sources"])


report = [
    "# Permission leakage", "",
    f"{len(questions)} questions ({len(restricted)} with a restricted answer), top {K}, {len(USERS)} users.", "",
    "## Restricted chunks returned", "",
    "| User | " + " | ".join(WAYS) + " | MCP search | Map | Neighbors |",
    "| --- |" + " --- |" * (len(WAYS) + 3), *lines, "",
    f"**Total leaks: {leaks}.** Results with fewer than {K} chunks: {short}. Requests logged: {logged} of {asked}.", "",
    "## Who finds the restricted answers (hybrid)", "",
    "| Question | Group | " + " | ".join(USERS) + " |", "| --- | --- |" + " --- |" * len(USERS),
    *(f"| {q['question']} | {q['group']} | " + " | ".join("found" if finds(u, q) else "-" for u in USERS) + " |" for q in restricted),
    "", "## What filtering afterwards would have left", "",
    f"Chunks an employee would keep if the unfiltered top {K} were filtered after the search (hybrid).", "",
    "| Question | Kept |", "| --- | --- |",
]  # fmt: skip
for q in restricted:
    everything = hits["executive", "hybrid"][questions.index(q)]
    report.append(f"| {q['question']} | {sum(may_see('employee', h['catalog'], h['source_uri']) for h in everything)} of {K} |")
text = "\n".join(report) + "\n"
(ROOT / "eval/results/leakage.md").write_text(text)
print(text)
if leaks or logged != asked:
    raise SystemExit(f"FAILED: {leaks} leaks, {logged} of {asked} requests logged.")
