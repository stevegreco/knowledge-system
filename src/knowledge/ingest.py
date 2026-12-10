"""Load the corpus into Postgres: `uv run ingest`.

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
from knowledge.config import ACCESS_RULES, CORPUS, DATABASE_URL, EMBEDDING_MODEL, SCHEMA
from knowledge.embed import embed_passages
from knowledge.parse import parse

DOC_TYPES = {".md": "markdown", ".html": "html", ".pdf": "pdf"}


def ingest(conn: psycopg.Connection, corpus: Path, force: bool = False) -> dict:
    """Bring the database in line with the files in `corpus`. Needs an autocommit connection."""
    conn.execute(SCHEMA.read_text())
    register_vector(conn)

    files = sorted(p for p in corpus.rglob("*") if p.suffix in DOC_TYPES)
    if not files:  # otherwise a wrong path would prune the whole database
        raise SystemExit(f"No documents in {corpus}. Run scripts/download_corpus.sh first.")
    check_model(conn, force)

    known = dict(conn.execute("SELECT source_uri, content_hash FROM documents").fetchall())
    run_id = conn.execute("INSERT INTO ingest_runs DEFAULT VALUES RETURNING id").fetchone()[0]
    counts = dict(seen=len(files), skipped=0, updated=0, deleted=0, failed=0)
    errors = []

    for path in files:
        uri = path.relative_to(corpus).as_posix()
        try:
            relabel(conn, uri)  # before anything can skip or fail: access can change when the text does not
            content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            if known.get(uri) == content_hash and not force:
                counts["skipped"] += 1
                continue
            store(conn, path, uri, content_hash)
            counts["updated"] += 1
            if counts["updated"] % 50 == 0:
                print(f"  {counts['updated']} documents processed", flush=True)
        except Exception as error:  # one bad file must not stop the run
            counts["failed"] += 1
            errors.append({"source_uri": uri, "error": f"{type(error).__name__}: {error}"})

    uris = [p.relative_to(corpus).as_posix() for p in files]
    # Chunks go too, through ON DELETE CASCADE.
    counts["deleted"] = conn.execute(
        "DELETE FROM documents WHERE NOT source_uri = ANY(%s)", (uris,)
    ).rowcount
    conn.execute(
        """UPDATE ingest_runs SET finished_at = now(), seen = %(seen)s, skipped = %(skipped)s,
           updated = %(updated)s, deleted = %(deleted)s, failed = %(failed)s, errors = %(errors)s
           WHERE id = %(id)s""",
        {**counts, "errors": Jsonb(errors), "id": run_id},
    )
    return {**counts, "errors": errors}


def check_model(conn: psycopg.Connection, force: bool) -> None:
    """Vectors from two models can't be compared, so never mix them in one column."""
    stored = {m for (m,) in conn.execute("SELECT DISTINCT embedding_model FROM chunks")}
    if stored - {EMBEDDING_MODEL} and not force:
        raise SystemExit(f"Stored vectors came from {stored}. Run `uv run ingest --force` to re-embed.")


def access_groups(uri: str) -> list[str]:
    return next((groups for prefix, groups in ACCESS_RULES.items() if uri.startswith(prefix)), ["everyone"])


def relabel(conn: psycopg.Connection, uri: str) -> None:
    """Apply the current access rules to a document that is already stored."""
    values = {"groups": access_groups(uri), "uri": uri}
    with conn.transaction():
        conn.execute(
            "UPDATE documents SET access_groups = %(groups)s WHERE source_uri = %(uri)s AND access_groups <> %(groups)s",
            values,
        )
        conn.execute(
            """UPDATE chunks c SET access_groups = %(groups)s FROM documents d
               WHERE d.id = c.document_id AND d.source_uri = %(uri)s AND c.access_groups <> %(groups)s""",
            values,
        )


def store(conn: psycopg.Connection, path: Path, uri: str, content_hash: str) -> None:
    # The slow work happens before the transaction opens.
    parsed = parse(path)
    chunks = chunk_document(parsed.title, parsed.text)
    vectors = embed_passages([c.embedding_text for c in chunks]) if chunks else []
    groups = access_groups(uri)
    metadata = Jsonb({"legacy": is_legacy(uri)})

    # All or nothing: a reader sees the old chunks or the new ones, never a mix.
    with conn.transaction():
        document_id = conn.execute(
            """INSERT INTO documents (source_uri, title, doc_type, owner, content_hash, parsed_text, access_groups)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (source_uri) DO UPDATE SET
                   title = EXCLUDED.title, owner = EXCLUDED.owner,
                   content_hash = EXCLUDED.content_hash, parsed_text = EXCLUDED.parsed_text,
                   access_groups = EXCLUDED.access_groups,
                   updated_at = now()
               RETURNING id""",
            (uri, parsed.title, DOC_TYPES[path.suffix], owner(uri), content_hash, parsed.text, groups),
        ).fetchone()[0]
        conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO chunks (document_id, chunk_index, section_path, text,
                                       embedding, embedding_model, metadata, access_groups)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                [
                    (document_id, i, c.section_path, c.text, v, EMBEDDING_MODEL, metadata, groups)
                    for i, (c, v) in enumerate(zip(chunks, vectors))
                ],
            )


def owner(uri: str) -> str | None:
    """markdown/finance/expenses.md -> finance. PDFs aren't filed by section."""
    parts = uri.split("/")
    return Path(parts[1]).stem if len(parts) > 1 and parts[0] != "pdf" else None


def is_legacy(uri: str) -> bool:
    """Superseded versions: anything under legacy/, or named like terms-v2.html."""
    return bool(re.search(r"/legacy|-v\d+\.\w+$", uri))


def main() -> None:
    args = argparse.ArgumentParser(description="Load the corpus into Postgres.")
    args.add_argument("--force", action="store_true", help="reprocess unchanged files too")
    force = args.parse_args().force

    started = time.perf_counter()
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        result = ingest(conn, CORPUS, force)
        total = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    errors = result.pop("errors")
    print(", ".join(f"{k} {v}" for k, v in result.items()))
    print(f"{total} chunks in the database. Took {time.perf_counter() - started:.1f}s.")
    for e in errors:
        print(f"  FAILED {e['source_uri']}: {e['error']}")
