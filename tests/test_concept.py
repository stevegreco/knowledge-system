"""read_concept's endpoint: one concept and its links, never anything the user may not see. Throwaway schema."""

import psycopg
import pytest
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from knowledge import api
from knowledge.api import Asker, get_concept
from knowledge.config import DATABASE_URL, SCHEMA_SQL

EMPLOYEE = Asker("employee", "test", ["everyone"])


@pytest.fixture
def conn(monkeypatch):
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("DROP SCHEMA IF EXISTS test_concept CASCADE")
        conn.execute("CREATE SCHEMA test_concept")
        conn.execute("SET search_path TO test_concept, public")
        conn.execute(SCHEMA_SQL)

        def add(path, groups, links=(), description=""):
            concept = {"type": "Mission", "description": description, "status": "stable", "sources": [], "links": list(links)}
            conn.execute(
                "INSERT INTO documents (catalog, source_uri, title, doc_type, content_hash, parsed_text, access_groups, metadata)"
                " VALUES ('spaceflight-mishaps', %s, %s, 'markdown', 'hash', %s, %s, %s)",
                (path, path.upper(), f"All about {path}.", groups, Jsonb({"concept": concept})),
            )

        # Links: one open, one restricted, one broken. The order in the file is kept.
        add("challenger.md", ["everyone"], ["secret.md", "fix.md", "missing.md"])
        add("fix.md", ["everyone"], description="The redesign.")
        add("secret.md", ["finance"])

        class Borrowed:  # the endpoint closes its connection; this one stays open for the test
            def __enter__(self):
                return conn

            def __exit__(self, *_):
                pass

        monkeypatch.setattr(api, "connect", Borrowed)
        yield conn
        conn.execute("DROP SCHEMA test_concept CASCADE")


def test_a_concept_comes_with_the_links_the_user_may_follow(conn):
    concept = get_concept("spaceflight-mishaps", "challenger.md", EMPLOYEE)
    assert concept.text == "All about challenger.md."
    assert "links" not in concept.concept
    assert [(link.path, link.description) for link in concept.links] == [("fix.md", "The redesign.")]


def test_a_hidden_concept_looks_the_same_as_a_missing_one(conn):
    for path in ("secret.md", "nowhere.md"):
        with pytest.raises(HTTPException) as error:
            get_concept("spaceflight-mishaps", path, EMPLOYEE)
        assert error.value.status_code == 404 and error.value.detail == f"No concept {path} in spaceflight-mishaps."


def test_every_read_is_logged(conn):
    get_concept("spaceflight-mishaps", "challenger.md", EMPLOYEE)
    with pytest.raises(HTTPException):
        get_concept("spaceflight-mishaps", "secret.md", EMPLOYEE)
    rows = conn.execute("SELECT question, mode, error FROM query_log ORDER BY id").fetchall()
    assert rows == [("spaceflight-mishaps/challenger.md", "read", None), ("spaceflight-mishaps/secret.md", "read", "not found")]
