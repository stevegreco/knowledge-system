"""Print one document's chunks, to see where the boundaries fall.

Run with: uv run python scripts/show_chunks.py finance/expenses.md
Any part of the path works; the first match is shown.
"""

import sys

import psycopg

from knowledge.config import DATABASE_URL
from knowledge.embed import token_spans

with psycopg.connect(DATABASE_URL) as conn:
    document = conn.execute(
        "SELECT id, source_uri, title FROM documents WHERE strpos(source_uri, %s) > 0 ORDER BY source_uri",
        (sys.argv[1],),
    ).fetchone()
    if not document:
        sys.exit(f"No document matches {sys.argv[1]!r}")
    chunks = conn.execute(
        "SELECT chunk_index, section_path, text FROM chunks WHERE document_id = %s ORDER BY chunk_index",
        (document[0],),
    ).fetchall()

print(f"{document[1]}: {document[2]} ({len(chunks)} chunks)")
for index, path, text in chunks:
    print(f"\n=== {index} | {len(token_spans(text))} tokens | {path}\n{text}")
