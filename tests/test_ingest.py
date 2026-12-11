"""Runs against the real Postgres, in a throwaway schema."""

import psycopg
import pytest

from knowledge.config import DATABASE_URL, SCHEMA_SQL, Catalog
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


def catalog(folder, name="fruit", **options):
    return Catalog(name, "For tests.", folder, **options)


def counts(result):
    return {k: result[k] for k in ("skipped", "updated", "deleted", "failed")}


def texts(conn):
    return [t for (t,) in conn.execute("SELECT text FROM chunks ORDER BY text")]


def test_rerun_skips_updates_prunes_and_survives_failures(conn, tmp_path):
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    a.write_text("Apples are red.")
    b.write_text("Bananas are yellow.")
    assert counts(ingest(conn, catalog(tmp_path))) == dict(skipped=0, updated=2, deleted=0, failed=0)
    assert counts(ingest(conn, catalog(tmp_path))) == dict(skipped=2, updated=0, deleted=0, failed=0)

    a.write_text("Apples are green.")
    assert counts(ingest(conn, catalog(tmp_path))) == dict(skipped=1, updated=1, deleted=0, failed=0)
    assert texts(conn) == ["Apples are green.", "Bananas are yellow."]

    b.unlink()
    (tmp_path / "broken.pdf").write_text("not a pdf")
    result = ingest(conn, catalog(tmp_path))
    assert counts(result) == dict(skipped=1, updated=0, deleted=1, failed=1)
    assert result["errors"][0]["source_uri"] == "broken.pdf"
    assert texts(conn) == ["Apples are green."]


def test_empty_corpus_does_not_wipe_the_database(conn, tmp_path):
    with pytest.raises(SystemExit):
        ingest(conn, catalog(tmp_path))


def test_legacy_names():
    assert is_legacy("html/legal/legacy/privacy-statement.html")
    assert is_legacy("html/legal/testing-agreement-v3.html")
    assert not is_legacy("html/legal/testing-agreement.html")


def test_a_new_access_rule_reaches_files_that_did_not_change_or_no_longer_parse(conn, tmp_path, monkeypatch):
    (tmp_path / "same.md").write_text("Apples are red.")
    broken = tmp_path / "broken.html"
    broken.write_text("<p>Bananas are yellow, and this sentence is long enough to be kept.</p>")
    ingest(conn, catalog(tmp_path))
    labels = "SELECT DISTINCT d.access_groups, c.access_groups FROM documents d JOIN chunks c ON c.document_id = d.id"
    assert conn.execute(labels).fetchall() == [(["everyone"], ["everyone"])]

    broken.write_text("changed")
    monkeypatch.setattr(ingest_module, "store", lambda *_: 1 / 0)
    restricted = catalog(tmp_path, access_rules={"": ["people"]})
    assert counts(ingest(conn, restricted)) == dict(skipped=1, updated=0, deleted=0, failed=1)
    assert conn.execute(labels).fetchall() == [(["people"], ["people"])]


def test_ingesting_one_catalog_leaves_another_untouched(conn, tmp_path):
    """Both have the same two paths, so anything that looks at the path alone would mix them up."""
    fruit, cars = catalog(tmp_path / "fruit", "fruit"), catalog(tmp_path / "cars", "cars")
    for c, text in ((fruit, "Apples are red."), (cars, "Trucks are big.")):
        c.folder.mkdir()
        (c.folder / "index.md").write_text(text)
        (c.folder / "same.md").write_text("The same words in both.")
    everything = "SELECT d, c FROM documents d JOIN chunks c ON c.document_id = d.id WHERE d.catalog = %s ORDER BY c.id"
    stored = lambda c: conn.execute(everything, (c.name,)).fetchall()

    assert counts(ingest(conn, fruit)) == dict(skipped=0, updated=2, deleted=0, failed=0)
    before = stored(fruit)
    # Nothing is skipped, although same.md has a known path and hash: the other catalog's.
    assert counts(ingest(conn, cars)) == dict(skipped=0, updated=2, deleted=0, failed=0)
    assert stored(fruit) == before
    assert conn.execute("SELECT catalog, count(*) FROM chunks GROUP BY 1 ORDER BY 1").fetchall() == [("cars", 2), ("fruit", 2)]

    # Change, delete, relabel, and force, all at once.
    (cars.folder / "index.md").write_text("Trucks are huge.")
    (cars.folder / "same.md").unlink()
    restricted = catalog(cars.folder, "cars", access_rules={"": ["people"]})
    assert counts(ingest(conn, restricted, force=True)) == dict(skipped=0, updated=1, deleted=1, failed=0)
    assert stored(fruit) == before
    assert counts(ingest(conn, fruit)) == dict(skipped=2, updated=0, deleted=0, failed=0)
    assert stored(fruit) == before

    runs = conn.execute("SELECT catalog, deleted FROM ingest_runs ORDER BY id").fetchall()
    assert runs == [("fruit", 0), ("cars", 0), ("cars", 1), ("fruit", 0)]


def test_a_database_from_before_catalogs_becomes_company(conn):
    """Undoes the migration, adds a row the old way, and runs the schema twice."""
    conn.execute(SCHEMA_SQL)
    conn.execute("""
        DROP INDEX documents_catalog_source_uri;
        ALTER TABLE documents DROP COLUMN catalog, ADD CONSTRAINT documents_source_uri_key UNIQUE (source_uri);
        ALTER TABLE chunks DROP COLUMN catalog;
        INSERT INTO documents (source_uri, title, doc_type, content_hash, parsed_text) VALUES ('a.md', 'A', 'markdown', 'h', '')
    """)
    for _ in range(2):
        conn.execute(SCHEMA_SQL)
    assert conn.execute("SELECT catalog, source_uri FROM documents").fetchall() == [("company", "a.md")]
    insert = "INSERT INTO documents ({}source_uri, title, doc_type, content_hash, parsed_text) VALUES ({}'a.md', 'A', 'markdown', 'h', '')"
    conn.execute(insert.format("catalog, ", "'fruit', "))  # the same path in another catalog is fine now
    with pytest.raises(psycopg.errors.NotNullViolation):  # and forgetting the catalog is not
        conn.execute(insert.format("", ""))


def test_postgres_knows_how_common_each_catalog_is_after_an_ingest(conn, tmp_path):
    for i in range(3):
        (tmp_path / f"{i}.md").write_text("Apples are red.")
    ingest(conn, catalog(tmp_path))
    stats = "SELECT most_common_freqs FROM pg_stats WHERE schemaname = 'test_ingest' AND tablename = 'chunks' AND attname = 'catalog'"
    assert conn.execute(stats).fetchone() == ([1.0],)


def test_a_page_that_turns_into_a_redirect_is_pruned(conn, tmp_path):
    (tmp_path / "stays.md").write_text("Apples are red.")
    moved = tmp_path / "moved.md"
    moved.write_text("---\ntitle: Pears\n---\nPears are green. The word redirect_to: is fine here.")
    assert counts(ingest(conn, catalog(tmp_path))) == dict(skipped=0, updated=2, deleted=0, failed=0)
    moved.write_text("---\nredirect_to: 'fruit/pears.md'\n---\nThis document was moved.")
    assert counts(ingest(conn, catalog(tmp_path))) == dict(skipped=1, updated=0, deleted=1, failed=0)
    assert texts(conn) == ["Apples are red."]


def test_a_model_with_another_vector_length_is_refused_even_with_force(conn, tmp_path, monkeypatch):
    (tmp_path / "a.md").write_text("Apples are red.")
    ingest(conn, catalog(tmp_path))
    monkeypatch.setattr(ingest_module, "EMBEDDING_DIMENSIONS", 1024)
    with pytest.raises(SystemExit, match="another database"):
        ingest(conn, catalog(tmp_path), force=True)
    assert texts(conn) == ["Apples are red."]
