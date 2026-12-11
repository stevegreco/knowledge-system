"""Can the numbers in llm_calls be trusted?

Run with: uv run python scripts/check_usage.py           # free: is the table consistent with itself and the query log?
          uv run python scripts/check_usage.py --live    # about 2 cents: asks one question, and has Anthropic's free
                                                         # token counter count each prompt separately

Neither can prove what Anthropic bills. For that, compare the first table of scripts/usage.py with the
usage page in the Claude Console. It also includes anything else that uses the same account.
"""

import sys
from types import SimpleNamespace

import anthropic

from knowledge.answer import answer
from knowledge.config import PRICES, USERS
from knowledge.embed import embed_query
from knowledge.rerank import rerank
from knowledge.retrieve import retrieve
from knowledge.rewrite import rewrite
from knowledge.search import connect
from knowledge.usage import cost, track

QUESTION = "Is there a cap on vacation days?"
TOLERANCE = 0.02  # Anthropic calls its counter an estimate
problems = 0


def check(name: str, bad: int, of: int) -> None:
    global problems
    problems += bool(bad)
    print(f"{'FAIL' if bad else 'ok  '}  {name}: " + (f"{bad} of {of} wrong" if bad else f"{of} checked"))


def live(conn) -> None:
    real, seen = anthropic.Anthropic(), []

    def create(**request):
        counted = real.messages.count_tokens(**{k: v for k, v in request.items() if k != "max_tokens"})
        response = real.messages.create(**request)
        seen.append((response.id, request["model"], counted.input_tokens))
        return response

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    with track("script", "check_usage"):
        hits = retrieve(conn, QUESTION, embed_query(QUESTION), "hybrid", USERS["employee"], 30).hits
        rewrite(QUESTION, client)
        answer(QUESTION, rerank(QUESTION, hits, 10, client), client)

    wrong = 0
    for message_id, model, counted in seen:
        purpose, recorded = conn.execute("SELECT purpose, input_tokens FROM llm_calls WHERE message_id = %s", (message_id,)).fetchone()
        wrong += abs(recorded - counted) > TOLERANCE * counted
        print(f"      {purpose:8} {model:18} recorded {recorded:>6,}  counted {counted:>6,}  ({recorded / counted - 1:+.1%})")
    check("recorded prompt tokens match Anthropic's counter", wrong, len(seen))


with connect() as conn:
    if "--live" in sys.argv:
        live(conn)

    calls = conn.execute("SELECT model, input_tokens, output_tokens, cost_usd FROM llm_calls").fetchall()
    wrong = sum(m not in PRICES or abs(float(usd) - cost(m, i, o)) > 0.000001 for m, i, o, usd in calls)
    check("cost is tokens times today's price", wrong, len(calls))

    odd = conn.execute(
        "SELECT count(*) FROM llm_calls WHERE cache_write_tokens + cache_read_tokens > 0"
        " OR (model LIKE 'claude-haiku%' AND input_tokens > 100000)"
    ).fetchone()[0]
    check("no cached tokens or very long Haiku prompts, which PRICES doesn't cover", odd, len(calls))

    doubled = conn.execute("SELECT count(message_id) - count(DISTINCT message_id) FROM llm_calls").fetchone()[0]
    check("no reply recorded twice", doubled, len(calls))

    # How many calls to Claude each logged question must have made. Failed questions may have stopped early.
    asked = conn.execute("""
        SELECT q.cost_usd, coalesce(sum(c.cost_usd), 0), count(c.id) FILTER (WHERE c.purpose <> 'embed'),
               CASE q.mode WHEN 'rewrite' THEN 1 WHEN 'rerank' THEN 2 ELSE 0 END + (q.answered IS NOT NULL)::int, q.error
        FROM query_log q LEFT JOIN llm_calls c ON c.trace = q.trace
        WHERE q.trace IS NOT NULL GROUP BY q.id""").fetchall()
    check("each question costs the sum of its calls", sum(a != b for a, b, *_ in asked), len(asked))
    check("no call is missing or extra", sum(n != expected and not error for *_, n, expected, error in asked), len(asked))

sys.exit(bool(problems))
