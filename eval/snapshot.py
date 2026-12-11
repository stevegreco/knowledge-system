"""Did a change alter what search returns? Free and deterministic: no Claude.

Run with: uv run python eval/snapshot.py save     # before a change; writes data/cache/snapshot.json
          uv run python eval/snapshot.py check    # after it; exits 1 if anything differs
          add --loose to check: only fail if a question lost a passage hit (for changes meant to alter rankings)

It records, for every golden question, the chunk ids each free mode returns (with neighbors) for two users,
and what the API returns for /search, /corpus, /catalogs, /map, and /concept. Chunk ids belong to one
database, so the snapshot stays local (data/cache is not committed). Re-ingesting changes the ids: save again.
The API part needs the API running; scripts/with_api.sh starts one.
"""

import argparse
import json
import sys
import time
from statistics import median
from urllib.request import Request, urlopen

from golden import load_questions
from retrieval import found, is_passage

from knowledge.catalogs import ALL_CATALOGS
from knowledge.config import API_URL, ROOT
from knowledge.db import connect
from knowledge.embed import embed_query
from knowledge.retrieve import FREE_MODES, retrieve
from knowledge.search import neighbors

PATH = ROOT / "data/cache/snapshot.json"
K = 10
USERS = ("employee", "executive")


def call(path: str, user: str, body: dict | None = None) -> dict | list:
    headers = {"X-User": user, "X-Caller": "eval", "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(API_URL + path, data, headers), timeout=60) as response:
        return json.load(response)


def take() -> tuple[dict, dict]:
    from knowledge.config import USERS as GROUPS

    questions = [q for q in load_questions() + load_questions("golden-okf.jsonl") if q["type"] != "no-answer"]
    snapshot, timings = {"direct": {}, "api": {}, "hits": {}}, {mode: [] for mode in FREE_MODES}
    with connect() as conn:
        for q in questions:
            vector = embed_query(q["question"])
            for user in USERS:
                for mode in FREE_MODES:
                    started = time.perf_counter()
                    hits = retrieve(conn, q["question"], vector, mode, GROUPS[user], K, catalogs=ALL_CATALOGS).hits
                    timings[mode].append((time.perf_counter() - started) * 1000)
                    hits += neighbors(conn, vector, GROUPS[user], hits, catalogs=ALL_CATALOGS)
                    snapshot["direct"][f"{q['id']} {user} {mode}"] = [h.chunk_id for h in hits]
                    snapshot["hits"][f"{q['id']} {user} {mode}"] = found(q, hits[:5], is_passage)
    for q in questions:
        for user in USERS:
            reply = call("/search", user, {"question": q["question"], "k": K, "catalogs": ALL_CATALOGS})
            snapshot["api"][f"/search {q['id']} {user}"] = [h["chunk_id"] for h in reply["hits"]]
    for user in USERS:
        snapshot["api"][f"/corpus {user}"] = call("/corpus", user)
        snapshot["api"][f"/map {user}"] = call("/map", user)["chunk_ids"]
        concept = "/concept?catalog=classical-mythology&path=artifacts/aegis.md"
        snapshot["api"][f"/concept {user}"] = call(concept, user)
    snapshot["api"]["/catalogs"] = call("/catalogs", "employee")
    return snapshot, {mode: median(ms) for mode, ms in timings.items()}


def check(old: dict, new: dict, loose: bool) -> list[str]:
    problems = []
    lost = [key for key, hit in old["hits"].items() if hit and not new["hits"].get(key)]
    problems += [f"lost a passage hit: {key}" for key in lost]
    if not loose:
        for part in ("direct", "api"):
            problems += [f"{part} differs: {key}" for key in old[part] if old[part][key] != new[part].get(key)]
    return problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["save", "check"])
    parser.add_argument("--loose", action="store_true", help="only fail if a passage hit was lost")
    args = parser.parse_args()
    snapshot, timings = take()
    hits = sum(snapshot["hits"].values())
    print(f"Passage hits @5: {hits} of {len(snapshot['hits'])}. Median ms per search: "
          + ", ".join(f"{mode} {ms:.0f}" for mode, ms in timings.items()))
    if args.action == "save":
        PATH.parent.mkdir(parents=True, exist_ok=True)
        PATH.write_text(json.dumps(snapshot))
        print(f"Saved {PATH.relative_to(ROOT)}.")
    else:
        old = json.loads(PATH.read_text())
        print(f"Before: {sum(old['hits'].values())} passage hits.")
        problems = check(old, snapshot, args.loose)
        print("\n".join(problems[:30]) + (f"\n... and {len(problems) - 30} more" if len(problems) > 30 else ""))
        print(f"FAILED: {len(problems)} differences." if problems else "Snapshot matches.")
        sys.exit(bool(problems))
