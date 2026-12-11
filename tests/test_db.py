"""The embedding model check, in a throwaway schema."""

import psycopg
import pytest

from knowledge import db
from knowledge.config import DATABASE_URL, EMBEDDING_MODEL, SCHEMA_SQL


@pytest.fixture
def conn(monkeypatch):
    monkeypatch.setattr(db, "_model_checked", False)
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS test_db CASCADE")
        conn.execute("CREATE SCHEMA test_db")
        conn.execute("SET search_path TO test_db, public")
        conn.execute(SCHEMA_SQL)
        conn.execute("INSERT INTO documents (catalog, source_uri, title, doc_type, content_hash, parsed_text)"
                     " VALUES ('company', 'a.md', 'A', 'markdown', 'hash', '')")
        yield conn
        conn.execute("DROP SCHEMA test_db CASCADE")


def add_chunk(conn, model):
    conn.execute("INSERT INTO chunks (catalog, document_id, chunk_index, section_path, text, embedding, embedding_model)"
                 " SELECT 'company', id, (SELECT count(*) FROM chunks), 'A', 't', array_fill(0.1, ARRAY[384])::vector, %s"
                 " FROM documents", (model,))


def test_vectors_from_another_model_are_refused(conn):
    add_chunk(conn, EMBEDDING_MODEL)
    add_chunk(conn, "some-other-model")
    with pytest.raises(RuntimeError, match="some-other-model"):
        db.check_model(conn)


def test_the_check_runs_once_per_process(conn):
    add_chunk(conn, EMBEDDING_MODEL)
    db.check_model(conn)
    add_chunk(conn, "some-other-model")
    db.check_model(conn)  # already checked: no second scan
