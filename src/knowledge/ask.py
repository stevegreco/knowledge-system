"""Ask from the terminal: uv run ask "How much is the DZ award worth?"

uv run ask --catalog company "..." searches one catalog instead of all. Repeat --catalog for several.
KNOWLEDGE_USER=executive uv run ask "..." asks as another test user.
"""

import argparse
import sys
import time

from knowledge.answer import answer
from knowledge.claude import AnswerError
from knowledge.config import ALL_CATALOGS, ANSWER_MODE, CATALOGS, KNOWLEDGE_USER, USERS
from knowledge.embed import embed_query
from knowledge.query_log import log_query
from knowledge.retrieve import retrieve
from knowledge.search import connect, neighbors
from knowledge.usage import track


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
    entry = dict(username=KNOWLEDGE_USER, caller="cli", question=question, mode=ANSWER_MODE, catalogs=catalogs)
    with connect() as conn, track("cli") as trace:
        entry["trace"] = trace
        try:
            started = time.perf_counter()
            vector, groups = embed_query(question), USERS[KNOWLEDGE_USER]
            found = retrieve(conn, question, vector, ANSWER_MODE, groups, catalogs=catalogs)
            found.hits += neighbors(conn, vector, groups, found.hits, catalogs=catalogs)
            searched = time.perf_counter()
            entry |= dict(found=found, search_ms=(searched - started) * 1000)
            result = answer(question, found.hits, catalogs=catalogs)
            entry |= dict(answer=result, answer_ms=(time.perf_counter() - searched) * 1000)
        except AnswerError as error:
            log_query(conn, **entry, error=str(error))
            sys.exit(str(error))
        log_query(conn, **entry)

    print(f"\n{result.text}\n")
    for n in result.citations:
        hit = found.hits[n - 1]
        print(f"[{n}] {hit.section_path}\n    {hit.catalog}: {hit.source_uri}")
        for source in (hit.concept or {}).get("sources", []):  # an OKF concept names where its knowledge came from
            print(f"    Source: {source['resource']}")
    if result.invalid_citations:
        print(f"Warning: cites sources that don't exist: {result.invalid_citations}")
