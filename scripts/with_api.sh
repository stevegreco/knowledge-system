#!/usr/bin/env bash
# Runs a command against a fresh API on its own port, then stops the API.
# Usage: scripts/with_api.sh uv run python eval/leakage.py
# A separate port, so it never clashes with `make dev`, and always the current code.
set -euo pipefail

PORT=${VERIFY_PORT:-8001}
export API_URL="http://127.0.0.1:$PORT"
uv run uvicorn knowledge.api:app --port "$PORT" --log-level warning &
API=$!
trap 'kill $API 2>/dev/null; wait $API 2>/dev/null || true' EXIT

for _ in $(seq 60); do
  curl -fs "$API_URL/catalogs" >/dev/null && break
  kill -0 $API 2>/dev/null || { echo "The API did not start."; exit 1; }
  sleep 1
done
"$@"
