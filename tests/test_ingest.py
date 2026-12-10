"""Runs against the real Postgres, in a throwaway schema."""

import psycopg
import pytest

from knowledge.config import DATABASE_URL
from knowledge import ingest as ingest_module
from knowledge.ingest import ingest, is_legacy


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("DROP SCHEMA IF EXISTS test_ingest CASCADE")
        conn.execute("CREATE SCHEMA test_ingest")
        conn.execute("SET search_path TO test_ingest, public")
        yield conn
        conn.execute("DROP SCHEMA test_ingest CASCADE")


def counts(result):
    return {k: result[k] for k in ("skipped", "updated", "deleted", "failed")}


def texts(conn):
    return [t for (t,) in conn.execute("SELECT text FROM chunks ORDER BY text")]


def test_rerun_skips_updates_prunes_and_survives_failures(conn, tmp_path):
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    a.write_text("Apples are red.")
    b.write_text("Bananas are yellow.")
    assert counts(ingest(conn, tmp_path)) == dict(skipped=0, updated=2, deleted=0, failed=0)
    assert counts(ingest(conn, tmp_path)) == dict(skipped=2, updated=0, deleted=0, failed=0)

    a.write_text("Apples are green.")
    assert counts(ingest(conn, tmp_path)) == dict(skipped=1, updated=1, deleted=0, failed=0)
    assert texts(conn) == ["Apples are green.", "Bananas are yellow."]

    b.unlink()
    (tmp_path / "broken.pdf").write_text("not a pdf")
    result = ingest(conn, tmp_path)
    assert counts(result) == dict(skipped=1, updated=0, deleted=1, failed=1)
    assert result["errors"][0]["source_uri"] == "broken.pdf"
    assert texts(conn) == ["Apples are green."]


def test_empty_corpus_does_not_wipe_the_database(conn, tmp_path):
    with pytest.raises(SystemExit):
        ingest(conn, tmp_path)


def test_legacy_names():
    assert is_legacy("html/legal/legacy/privacy-statement.html")
    assert is_legacy("html/legal/testing-agreement-v3.html")
    assert not is_legacy("html/legal/testing-agreement.html")


def test_a_new_access_rule_reaches_files_that_did_not_change_or_no_longer_parse(conn, tmp_path, monkeypatch):
    (tmp_path / "same.md").write_text("Apples are red.")
    broken = tmp_path / "broken.html"
    broken.write_text("<p>Bananas are yellow, and this sentence is long enough to be kept.</p>")
    ingest(conn, tmp_path)
    labels = "SELECT DISTINCT d.access_groups, c.access_groups FROM documents d JOIN chunks c ON c.document_id = d.id"
    assert conn.execute(labels).fetchall() == [(["everyone"], ["everyone"])]

    broken.write_text("changed")
    monkeypatch.setattr(ingest_module, "store", lambda *_: 1 / 0)
    monkeypatch.setattr(ingest_module, "ACCESS_RULES", {"": ["people"]})
    assert counts(ingest(conn, tmp_path)) == dict(skipped=1, updated=0, deleted=0, failed=1)
    assert conn.execute(labels).fetchall() == [(["people"], ["people"])]
