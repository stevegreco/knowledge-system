"""Ask from the terminal: uv run ask "How much is the DZ award worth?"

KNOWLEDGE_USER=executive uv run ask "..." asks as another test user.
"""

import sys
import time

from knowledge.answer import answer
from knowledge.claude import AnswerError
from knowledge.config import ANSWER_MODE, KNOWLEDGE_USER, USERS
from knowledge.embed import embed_query
from knowledge.query_log import log_query
from knowledge.retrieve import retrieve
from knowledge.search import connect, neighbors
from knowledge.usage import track


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        sys.exit('Usage: uv run ask "your question"')
    if KNOWLEDGE_USER not in USERS:
        sys.exit(f"Unknown KNOWLEDGE_USER {KNOWLEDGE_USER!r}. Use one of: {', '.join(USERS)}")
    entry = dict(username=KNOWLEDGE_USER, caller="cli", question=question, mode=ANSWER_MODE)
    with connect() as conn, track("cli") as trace:
        entry["trace"] = trace
        try:
            started = time.perf_counter()
            vector, groups = embed_query(question), USERS[KNOWLEDGE_USER]
            found = retrieve(conn, question, vector, ANSWER_MODE, groups)
            found.hits += neighbors(conn, vector, groups, found.hits)
            searched = time.perf_counter()
            entry |= dict(found=found, search_ms=(searched - started) * 1000)
            result = answer(question, found.hits)
            entry |= dict(answer=result, answer_ms=(time.perf_counter() - searched) * 1000)
        except AnswerError as error:
            log_query(conn, **entry, error=str(error))
            sys.exit(str(error))
        log_query(conn, **entry)

    print(f"\n{result.text}\n")
    for n in result.citations:
        print(f"[{n}] {found.hits[n - 1].section_path}\n    {found.hits[n - 1].source_uri}")
    if result.invalid_citations:
        print(f"Warning: cites sources that don't exist: {result.invalid_citations}")
