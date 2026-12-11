"""A fresh database must come out the same as the one in use, which was built step by step.

If this fails after a change to sql/schema.sql, the CREATE TABLE and the ALTER below it disagree,
or the change never reached the database in use: run `make ingest`, which applies the schema.
"""

import psycopg
import pytest

from knowledge.config import DATABASE_URL, SCHEMA_SQL

TABLES = ("documents", "chunks", "ingest_runs", "query_log", "llm_calls")

COLUMNS = """
    SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
           pg_get_expr(d.adbin, d.adrelid), a.attgenerated
    FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace
    LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
    WHERE n.nspname = %s AND c.relname = ANY(%s) AND a.attnum > 0 AND NOT a.attisdropped
"""
INDEXES = "SELECT tablename, indexname, replace(indexdef, %s || '.', '') FROM pg_indexes WHERE schemaname = %s AND tablename = ANY(%s)"


def shape(conn, schema: str) -> tuple[set, set]:
    return (set(conn.execute(COLUMNS, (schema, list(TABLES))).fetchall()),
            set(conn.execute(INDEXES, (schema, schema, list(TABLES))).fetchall()))


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS test_schema CASCADE")
        conn.execute("CREATE SCHEMA test_schema")
        conn.execute("SET search_path TO test_schema, public")
        conn.execute(SCHEMA_SQL)
        conn.execute(SCHEMA_SQL)  # safe to run twice
        yield conn
        conn.execute("DROP SCHEMA test_schema CASCADE")


def test_a_fresh_database_matches_the_one_in_use(conn):
    fresh_columns, fresh_indexes = shape(conn, "test_schema")
    live_columns, live_indexes = shape(conn, "public")
    assert {t for t, *_ in fresh_columns} == set(TABLES)
    assert fresh_columns == live_columns, (fresh_columns - live_columns, live_columns - fresh_columns)
    assert fresh_indexes == live_indexes, (fresh_indexes - live_indexes, live_indexes - fresh_indexes)


def test_an_insert_without_a_catalog_fails(conn):
    with pytest.raises(psycopg.errors.NotNullViolation):
        conn.execute("INSERT INTO documents (source_uri, title, doc_type, content_hash, parsed_text) VALUES ('a', 'A', 'markdown', 'h', '')")
