"""Ask from the terminal: uv run ask "How much is the DZ award worth?"

uv run ask --catalog company "..." searches one catalog instead of all. Repeat --catalog for several.
KNOWLEDGE_USER=executive uv run ask "..." asks as another test user.
"""

import argparse
import sys

from knowledge.catalogs import ALL_CATALOGS, CATALOGS
from knowledge.claude import ServiceError
from knowledge.config import ANSWER_MODE, KNOWLEDGE_USER, USERS
from knowledge.pipeline import answer_from, find, logged
from knowledge.db import connect


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the knowledge base a question.")
    parser.add_argument("question", nargs="+")
    parser.add_argument("--catalog", action="append", choices=CATALOGS, help="search only this one; repeat for several")
    args = parser.parse_args()
    question, catalogs = " ".join(args.question).strip(), args.catalog or ALL_CATALOGS
    if not question:
        parser.error("the question is empty")
    if KNOWLEDGE_USER not in USERS:
        sys.exit(f"Unknown KNOWLEDGE_USER {KNOWLEDGE_USER!r}. Use one of: {', '.join(USERS)}")
    try:
        with connect() as conn, logged(conn, KNOWLEDGE_USER, "cli", question, ANSWER_MODE, catalogs) as entry:
            groups = USERS[KNOWLEDGE_USER]
            found = find(conn, question, groups, ANSWER_MODE, catalogs=catalogs, with_neighbors=True, entry=entry).result
            result = answer_from(question, found.hits, catalogs=catalogs, entry=entry)
    except ServiceError as error:
        sys.exit(str(error))

    print(f"\n{result.text}\n")
    for n in result.citations:
        hit = found.hits[n - 1]
        print(f"[{n}] {hit.section_path}\n    {hit.catalog}: {hit.source_uri}")
        for source in (hit.concept or {}).get("sources", []):  # an OKF concept names where its knowledge came from
            print(f"    Source: {source['resource']}")
    if result.invalid_citations:
        print(f"Warning: cites sources that don't exist: {result.invalid_citations}")
