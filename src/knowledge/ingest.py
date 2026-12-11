"""Load the catalogs into Postgres: `uv run ingest`, or `uv run ingest --catalog company` for one.

Each catalog is ingested on its own: what one run skips, relabels, or deletes never touches another catalog.
Re-running is cheap: files whose content hash hasn't changed are skipped.
`--force` reprocesses everything, for when the settings or the code changed.
"""

import argparse
import hashlib
import re
import time
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from knowledge.chunk import chunk_document
from knowledge.catalogs import CATALOGS, Catalog
from knowledge.config import DATABASE_URL, EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, SCHEMA_SQL
from knowledge.embed import embed_passages
from knowledge.parse import concept_links, concept_metadata, is_concept, is_redirect, parse
from knowledge.usage import track

DOC_TYPES = {".md": "markdown", ".html": "html", ".pdf": "pdf"}


def ingest(conn: psycopg.Connection, catalog: Catalog, force: bool = False) -> dict:
    """Bring one catalog in line with the files in its folder. Needs an autocommit connection."""
    conn.execute(SCHEMA_SQL)
    register_vector(conn)

    # Leaving redirects out here also prunes a page that has turned into one.
    files = sorted(
        p
        for p in catalog.folder.rglob("*")
        if (is_concept(p) if catalog.okf else p.suffix in DOC_TYPES and not is_redirect(p))
    )
    if not files:  # otherwise a wrong path would prune the whole catalog
        raise SystemExit(f"No documents for {catalog.name} in {catalog.folder}. Download them first.")
    check_model(conn, force)

    known = dict(
        conn.execute("SELECT source_uri, content_hash FROM documents WHERE catalog = %s", (catalog.name,)).fetchall()
    )
    run_id = conn.execute("INSERT INTO ingest_runs (catalog) VALUES (%s) RETURNING id", (catalog.name,)).fetchone()[0]
    counts = dict(seen=len(files), skipped=0, updated=0, deleted=0, failed=0)
    errors = []
    uris = [p.relative_to(catalog.folder).as_posix() for p in files]
    relabel(conn, catalog, uris)  # before anything can skip or fail: access can change when the text does not

    for path, uri in zip(files, uris):
        try:
            content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            if known.get(uri) == content_hash and not force:
                counts["skipped"] += 1
                continue
            store(conn, catalog, path, uri, content_hash)
            counts["updated"] += 1
            if counts["updated"] % 50 == 0:
                print(f"  {counts['updated']} documents processed", flush=True)
        except Exception as error:  # one bad file must not stop the run
            counts["failed"] += 1
            errors.append({"source_uri": uri, "error": f"{type(error).__name__}: {error}"})

    # Without the catalog, "not in this folder" would include every document of every other catalog.
    # Chunks go too, through ON DELETE CASCADE.
    counts["deleted"] = conn.execute(
        "DELETE FROM documents WHERE catalog = %s AND NOT source_uri = ANY(%s)", (catalog.name, uris)
    ).rowcount
    # Refresh what Postgres knows about the values in each column. Without it, it guesses that a catalog filter
    # keeps almost nothing, and then skips the HNSW index. Results stay right, so only the speed gives it away.
    conn.execute("ANALYZE documents, chunks")
    conn.execute(
        """UPDATE ingest_runs SET finished_at = now(), seen = %(seen)s, skipped = %(skipped)s,
           updated = %(updated)s, deleted = %(deleted)s, failed = %(failed)s, errors = %(errors)s
           WHERE id = %(id)s""",
        {**counts, "errors": Jsonb(errors), "id": run_id},
    )
    return {**counts, "errors": errors}


def check_model(conn: psycopg.Connection, force: bool) -> None:
    """Vectors from two models can't be compared, so this looks at every catalog: one search can cover them all."""
    # pgvector keeps the length of a vector column here. --force can't change it, so it's checked either way.
    length = conn.execute(
        "SELECT atttypmod FROM pg_attribute WHERE attrelid = 'chunks'::regclass AND attname = 'embedding'"
    ).fetchone()[0]
    if length != EMBEDDING_DIMENSIONS:
        raise SystemExit(
            f"This database holds vectors of {length} numbers, but {EMBEDDING_MODEL} makes {EMBEDDING_DIMENSIONS}. "
            "Point DATABASE_URL at another database."
        )
    stored = {m for (m,) in conn.execute("SELECT DISTINCT embedding_model FROM chunks")}
    if stored - {EMBEDDING_MODEL} and not force:
        raise SystemExit(f"Stored vectors came from {stored}. Run `uv run ingest --force` to re-embed.")


def access_groups(catalog: Catalog, uri: str) -> list[str]:
    return next((groups for prefix, groups in catalog.access_rules.items() if uri.startswith(prefix)), ["everyone"])


# One statement per table for the whole catalog, rather than two per file. Groups travel as text joined by
# commas, because Postgres arrays of arrays must all be the same length.
RELABEL_SQL = """
    WITH rules (uri, groups) AS (SELECT u, string_to_array(g, ',') FROM unnest(%(uris)s::text[], %(groups)s::text[]) AS r (u, g))
    UPDATE {table} SET access_groups = rules.groups
    FROM documents d JOIN rules ON rules.uri = d.source_uri
    WHERE d.catalog = %(catalog)s AND {match} AND {table}.access_groups <> rules.groups
"""


def relabel(conn: psycopg.Connection, catalog: Catalog, uris: list[str]) -> None:
    """Apply the current access rules to the documents that are already stored."""
    values = {"catalog": catalog.name, "uris": uris, "groups": [",".join(access_groups(catalog, u)) for u in uris]}
    with conn.transaction():
        conn.execute(RELABEL_SQL.format(table="chunks", match="chunks.document_id = d.id"), values)
        conn.execute(RELABEL_SQL.format(table="documents", match="documents.id = d.id"), values)


def store(conn: psycopg.Connection, catalog: Catalog, path: Path, uri: str, content_hash: str) -> None:
    # The slow work happens before the transaction opens.
    parsed = parse(path, catalog.cleanup)
    chunks = chunk_document(parsed.title, parsed.text)
    vectors = embed_passages([c.embedding_text for c in chunks]) if chunks else []
    groups = access_groups(catalog, uri)
    metadata, document_metadata = {"legacy": is_legacy(uri)}, {}
    if catalog.okf:
        metadata["concept"] = concept_metadata(path, catalog.folder)
        # Links only on the document: read_concept needs them, search doesn't.
        document_metadata["concept"] = {**metadata["concept"], "links": concept_links(path, catalog.folder)}
    metadata = Jsonb(metadata)

    # All or nothing: a reader sees the old chunks or the new ones, never a mix.
    with conn.transaction():
        document_id = conn.execute(
            """INSERT INTO documents (catalog, source_uri, title, doc_type, owner, content_hash, parsed_text, access_groups,
                                     metadata)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (catalog, source_uri) DO UPDATE SET
                   title = EXCLUDED.title, owner = EXCLUDED.owner,
                   content_hash = EXCLUDED.content_hash, parsed_text = EXCLUDED.parsed_text,
                   access_groups = EXCLUDED.access_groups, metadata = EXCLUDED.metadata,
                   updated_at = now()
               RETURNING id""",
            (catalog.name, uri, parsed.title, DOC_TYPES[path.suffix], owner(uri, catalog.okf), content_hash, parsed.text, groups,
             Jsonb(document_metadata)),
        ).fetchone()[0]
        conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO chunks (catalog, document_id, chunk_index, section_path, text,
                                       embedding, embedding_model, metadata, access_groups)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                [
                    (catalog.name, document_id, i, c.section_path, c.text, v, EMBEDDING_MODEL, metadata, groups)
                    for i, (c, v) in enumerate(zip(chunks, vectors))
                ],
            )


def owner(uri: str, okf: bool = False) -> str | None:
    """markdown/finance/expenses.md -> finance. PDFs aren't filed by section. In a bundle: deities/zeus.md -> deities."""
    parts = uri.split("/")
    if okf:
        return parts[0] if len(parts) > 1 else None
    return Path(parts[1]).stem if len(parts) > 1 and parts[0] != "pdf" else None


def is_legacy(uri: str) -> bool:
    """Superseded versions: anything under legacy/, or named like terms-v2.html."""
    return bool(re.search(r"/legacy|-v\d+\.\w+$", uri))


def main() -> None:
    args = argparse.ArgumentParser(description="Load the catalogs into Postgres.")
    args.add_argument("--catalog", choices=CATALOGS, help="load only this one (default: all)")
    args.add_argument("--force", action="store_true", help="reprocess unchanged files too")
    args = args.parse_args()

    started = time.perf_counter()
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn, track("ingest"):
        for name in [args.catalog] if args.catalog else CATALOGS:
            result = ingest(conn, CATALOGS[name], args.force)
            errors = result.pop("errors")
            print(f"{name}: " + ", ".join(f"{k} {v}" for k, v in result.items()))
            for e in errors:
                print(f"  FAILED {e['source_uri']}: {e['error']}")
        total = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    print(f"{total} chunks in the database. Took {time.perf_counter() - started:.1f}s.")
