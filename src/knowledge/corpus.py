"""What the corpus consists of, counted from the database, so it shows what was really ingested."""

from dataclasses import dataclass

import psycopg

# LEFT JOIN, because a document without any text has no chunks but is still a document.
# DISTINCT, because the join repeats a document once for each of its chunks.
CORPUS_SQL = """
    SELECT d.catalog, d.owner, d.doc_type, count(DISTINCT d.id), count(c.id)
    FROM documents d LEFT JOIN chunks c ON c.document_id = d.id AND c.access_groups && %(groups)s
    WHERE d.access_groups && %(groups)s
    GROUP BY d.catalog, d.owner, d.doc_type
    ORDER BY count(DISTINCT d.id) DESC, d.catalog, d.owner, d.doc_type
"""


@dataclass
class Part:
    catalog: str
    section: str | None  # top-level folder, such as finance; empty for PDFs
    doc_type: str
    documents: int
    chunks: int


@dataclass
class Corpus:
    total_documents: int  # everything ingested, including what the user may not see
    parts: list[Part]  # only what the user may see


def corpus(conn: psycopg.Connection, groups: list[str]) -> Corpus:
    total = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    return Corpus(total, [Part(*row) for row in conn.execute(CORPUS_SQL, {"groups": groups})])
