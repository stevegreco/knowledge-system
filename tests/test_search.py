"""Search against hand-made vectors, in a throwaway schema, so the right order is known."""

import numpy as np
import psycopg
import pytest
from pgvector.psycopg import register_vector

from knowledge.config import DATABASE_URL, SCHEMA
from knowledge.corpus import Part, corpus
from knowledge.search import METRICS, keyword_search, neighbors, search


ALL = ["everyone", "people"]


def vector(x, y):
    """A unit vector that only uses the first two of the 384 dimensions."""
    v = np.zeros(384, dtype=np.float32)
    v[:2] = x, y
    return v / np.linalg.norm(v)


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(conn)
        conn.execute("DROP SCHEMA IF EXISTS test_search CASCADE")
        conn.execute("CREATE SCHEMA test_search")
        conn.execute("SET search_path TO test_search, public")
        conn.execute(SCHEMA.read_text())
        conn.execute(
            "INSERT INTO documents (source_uri, title, doc_type, content_hash, parsed_text)"
            " VALUES ('a.md', 'A', 'markdown', 'hash', '')"
        )
        for i, (text, v) in enumerate([("far", (0, 1)), ("near", (1, 0.1)), ("middle", (1, 1))]):
            conn.execute(
                "INSERT INTO chunks (document_id, chunk_index, section_path, text, embedding, embedding_model, metadata, access_groups)"
                " SELECT id, %s, 'A', %s, %s, 'test', '{\"legacy\": false}', %s FROM documents",
                (i, text, vector(*v), ["people"] if text == "near" else ["everyone"]),
            )
        yield conn
        conn.execute("DROP SCHEMA test_search CASCADE")


@pytest.mark.parametrize("metric", METRICS)
def test_every_metric_ranks_unit_vectors_the_same(conn, metric):
    hits = search(conn, vector(1, 0), ALL, k=3, metric=metric).hits
    assert [h.text for h in hits] == ["near", "middle", "far"]


def test_exact_search_never_uses_the_index(conn):
    conn.execute("SET enable_seqscan = off")  # make Postgres prefer the index even for 3 rows
    assert not search(conn, vector(1, 0), ALL, k=2, exact=True).used_index
    assert search(conn, vector(1, 0), ALL, k=2, exact=False).used_index
    assert not search(conn, vector(1, 0), ALL, k=2, exact=False, metric="l2").used_index


def test_keyword_search_needs_one_shared_word_not_all(conn):
    hits = keyword_search(conn, "Which chunk is in the middle of the list?", vector(1, 0), ALL).hits
    assert [h.text for h in hits] == ["middle"]


@pytest.mark.parametrize("exact", [True, False])
def test_a_restricted_chunk_gives_its_place_to_the_next_best(conn, exact):
    conn.execute("SET enable_seqscan = off")
    hits = search(conn, vector(1, 0), ["everyone"], k=2, exact=exact, ef_search=1).hits
    assert [h.text for h in hits] == ["middle", "far"]  # still two, although "near" was closest


def test_keyword_search_hides_restricted_chunks(conn):
    assert [h.text for h in keyword_search(conn, "near", vector(1, 0), ["people"]).hits] == ["near"]
    assert keyword_search(conn, "near", vector(1, 0), ["everyone"]).hits == []


def test_an_unlabelled_chunk_is_hidden_from_everyone(conn):
    conn.execute("UPDATE chunks SET access_groups = DEFAULT")
    assert search(conn, vector(1, 0), ALL).hits == []


def test_neighbors_stay_in_the_section_and_hide_restricted_chunks(conn):
    middle = keyword_search(conn, "middle", vector(1, 0), ALL).hits  # comes right after "near"
    assert [h.text for h in neighbors(conn, vector(1, 0), ALL, middle, 1)] == ["near"]
    assert [h.text for h in neighbors(conn, vector(1, 0), ALL, middle, 2)] == ["far", "near"]
    assert neighbors(conn, vector(1, 0), ALL, middle, 0) == []
    assert neighbors(conn, vector(1, 0), ["everyone"], middle, 1) == []
    conn.execute("UPDATE chunks SET section_path = 'B' WHERE text = 'near'")
    assert neighbors(conn, vector(1, 0), ALL, middle, 1) == []


def test_every_search_returns_the_document_title_and_type(conn):
    middle = keyword_search(conn, "middle", vector(1, 0), ALL).hits
    for hits in (middle, search(conn, vector(1, 0), ALL).hits, neighbors(conn, vector(1, 0), ALL, middle)):
        assert {(h.title, h.doc_type) for h in hits} == {("A", "markdown")}


def test_corpus_counts_each_document_once_and_hides_restricted_ones(conn):
    conn.execute("UPDATE documents SET owner = 'finance', access_groups = '{everyone}'")
    conn.execute(
        "INSERT INTO documents (source_uri, title, doc_type, content_hash, parsed_text, access_groups)"
        " VALUES ('empty.pdf', 'Empty', 'pdf', 'hash', '', '{people}')"
    )
    everything = corpus(conn, ALL)
    assert everything.total_documents == 2
    assert everything.parts == [Part("finance", "markdown", 1, 3), Part(None, "pdf", 1, 0)]
    limited = corpus(conn, ["everyone"])
    assert limited.total_documents == 2
    assert limited.parts == [Part("finance", "markdown", 1, 2)]
