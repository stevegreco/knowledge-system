"""Question rewriting: a small model rewords the question the way the documents might put it.

Search only finds passages whose words or meaning are close to the question. People and
documents often use different words for the same thing, and no ranking can fix a passage
that was never found. The original question is always searched too, in case a rewrite drifts.
"""

import anthropic
from pydantic import BaseModel

from knowledge.claude import ask_claude
from knowledge.catalogs import ALL_CATALOGS, describe
from knowledge.config import HELPER_EFFORT, HELPER_MODEL, REWRITES

SYSTEM = """\
You help search these catalogs of documents:

{catalogs}

People ask in everyday words, but the documents use the formal terms of their field.

Write {rewrites} search queries that could find the passage that answers the question.

- Replace everyday words with the terms these documents would use. Use different terms in each query.
- If the question has several parts, cover each part with its own query.
- Keep names, numbers, and codes exactly as written.
- Don't add words that fit almost every document in these catalogs, such as the company's name.
- Don't answer the question, and don't add facts to it."""


class Queries(BaseModel):
    queries: list[str]


def rewrite(
    question: str, client: anthropic.Anthropic | None = None, *, catalogs: list[str] = ALL_CATALOGS
) -> list[str]:
    system = SYSTEM.format(catalogs=describe(catalogs), rewrites=REWRITES)
    prompt = f"<question>{question}</question>"
    reply, _ = ask_claude("rewrite", HELPER_MODEL, HELPER_EFFORT, system, prompt, Queries, client)
    return [q.strip() for q in reply.queries if q.strip()][:REWRITES]
