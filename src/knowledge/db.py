"""The database connection that search, the API, the CLI, and the scripts share. Ingest makes its own."""

import psycopg
from pgvector.psycopg import register_vector

from knowledge.config import DATABASE_URL, EMBEDDING_MODEL

_model_checked = False


def connect() -> psycopg.Connection:
    """Autocommit, with vectors as numpy arrays. The first connection in a process also checks the embedding model."""
    conn = psycopg.connect(DATABASE_URL, autocommit=True)
    register_vector(conn)
    try:
        check_model(conn)
    except RuntimeError:
        conn.close()
        raise
    return conn


def check_model(conn: psycopg.Connection) -> None:
    """Questions are embedded with EMBEDDING_MODEL, so every stored vector must come from it too.

    `ingest --catalog X --force` re-embeds only one catalog, so this looks at all of them. It reads every chunk
    (about 13 ms), so it runs once per process: after changing the model, restart the API, as for any .env change.
    """
    global _model_checked
    if _model_checked:
        return
    other = conn.execute("SELECT embedding_model FROM chunks WHERE embedding_model <> %s LIMIT 1", (EMBEDDING_MODEL,)).fetchone()
    if other:
        raise RuntimeError(f"Some stored vectors came from {other[0]}, but questions use {EMBEDDING_MODEL}.")
    _model_checked = True
