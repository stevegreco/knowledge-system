# Run `make` to list the commands.

# The last file each download script writes, so if it exists, the download finished.
CORPUS := data/raw/corpus/pdf/customer_dpa_05_01_26.pdf
DOCS := data/raw/gitlab-docs/VERSION
OKF := data/raw/okf/VERSION

.PHONY: help setup install corpus db ingest dev api ui test snapshot verify stop

help: ## List the commands
	@awk -F ':.*## ' '/^[a-z]+:.*## / { printf "  make %-9s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

setup: install ingest ## Do everything needed before the first run; safe to repeat
	@echo
	@echo "Ready. For cited answers, set ANTHROPIC_API_KEY in .env. Then run: make dev"
	@test -f data/raw/corpus/pdf/gitlab-10-k.pdf || \
		echo "The 10-K PDF is missing. See the README for the manual download, then run: make ingest"

install: .env ## Install the Python and UI dependencies, and create .env if missing
	uv sync
	pnpm --dir ui install

.env:
	cp .env.example .env

corpus: ## Download the corpus, or update it to the latest handbook and docs
	./scripts/download_corpus.sh
	./scripts/download_gitlab_docs.sh
	./scripts/download_okf_bundles.sh

$(CORPUS):
	./scripts/download_corpus.sh

$(DOCS):
	./scripts/download_gitlab_docs.sh

$(OKF):
	./scripts/download_okf_bundles.sh

db: ## Start Postgres and wait until it accepts connections
	docker compose up -d --wait

ingest: .env $(CORPUS) $(DOCS) $(OKF) db ## Load new and changed corpus files into Postgres
	uv run ingest

dev: db ## Run the API and the UI together; Ctrl-C stops both
	$(MAKE) -j2 api ui

api: ## Run only the API, on port 8000
	uv run uvicorn knowledge.api:app --reload

ui: ## Run only the UI, on port 5173
	pnpm --dir ui dev

test: db ## Run the tests
	uv run pytest

snapshot: db ## Record what search returns now, before a change (free)
	./scripts/with_api.sh uv run python eval/snapshot.py save

# The model is already downloaded, so verifying never waits on Hugging Face, and its warnings stay quiet.
verify snapshot: export HF_HUB_OFFLINE = 1
verify snapshot: export TRANSFORMERS_VERBOSITY = error

verify: db ## Tests, golden quotes, snapshot, and leakage; run after every change (free, about 3 minutes)
	uv run python -m compileall -q src eval scripts tests  # catches syntax errors in scripts no test imports
	uv run pytest -q
	uv run python eval/check_golden.py
	uv run python eval/check_golden.py golden-okf.jsonl
	./scripts/with_api.sh sh -c 'uv run python eval/snapshot.py check $(LOOSE) && uv run python eval/leakage.py > /dev/null && echo "No leaks; every request logged."'
	@echo "Verified."

stop: ## Stop Postgres and keep its data
	docker compose down
