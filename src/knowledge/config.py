"""Every setting worth changing, in one place.

After changing a chunking or embedding setting, run `uv run ingest --force`:
unchanged files are skipped otherwise, so they would keep their old chunks.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "data/raw/corpus"
SCHEMA = ROOT / "sql/schema.sql"

# Settings in .env apply unless the shell already sets them. Empty ones are ignored.
if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text().splitlines():
        name, _, value = line.partition("=")
        if value.strip() and not name.startswith("#"):
            os.environ.setdefault(name.strip(), value.strip())

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://knowledge:knowledge@localhost:5432/knowledge"
)

# PDFs have no reliable title inside them, and the title goes into every chunk's path.
PDF_TITLES = {
    "gitlab-10-k.pdf": "GitLab 10-K Annual Report, Fiscal Year 2026",
    "customer_dpa_05_01_26.pdf": "GitLab Customer Data Processing Addendum (DPA)",
}

# Who may see what. The handbook is public, so these restrictions are made up for practice.
# The first matching path wins; everything else is open to everyone.
ACCESS_RULES = {
    "markdown/total-rewards/compensation/": ["people"],
    "markdown/people-group/people-business-partners/": ["people"],
    "markdown/people-group/people-compliance/": ["people"],
    "markdown/people-group/people-ops-tech-analytics/": ["people"],
    "markdown/finance/financial-planning-and-analysis/": ["finance"],
    "markdown/finance/accounting/": ["finance"],
    "markdown/finance/internal-audit/": ["finance"],
    "markdown/finance/tax/": ["finance"],
}
# Test users and their groups. A real system gets these from its login, never from the caller's word.
USERS = {
    "employee": ["everyone"],
    "people-partner": ["everyone", "people"],
    "executive": ["everyone", "people", "finance"],
}
# Who the MCP server and `ask` act as. The default is the user who can see the least.
KNOWLEDGE_USER = os.environ.get("KNOWLEDGE_USER", "employee")

# Embedding
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
MODEL_MAX_TOKENS = 512  # the model silently ignores anything past this
# bge models expect this in front of questions, never in front of documents.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

# Chunking, in tokens of the embedding model
CHUNK_TOKENS = 400
OVERLAP_TOKENS = 50

# Search
TOP_K = 10  # v1 used 5
EF_SEARCH = 40  # HNSW: candidates kept while walking the graph. Higher = better recall, slower.

# Hybrid search
RETRIEVAL_MODE = "hybrid"  # for plain searches: vector, keyword, or hybrid are free and local
CANDIDATES = 30  # chunks taken from each search before fusing
RRF_K = 60  # higher = being first in one list matters less than being in both

# Help from a small Claude model: rewriting the question and reranking the results
ANSWER_MODE = "rerank"  # for answers: any mode above, or rewrite or rerank (see retrieve.py)
REWRITES = 2  # extra wordings to search, next to the original question
HELPER_MODEL = "claude-haiku-5-5"  # small and cheap: it rewords and ranks, but never answers
HELPER_EFFORT = "low"

# Where the MCP server finds the API
API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")

# Answers
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")  # compared in eval/results/models.md
NEIGHBORS = 1  # chunks to add from each side of a found chunk, within its section. 0 turns it off.
ANSWER_EFFORT = "low"  # how much Claude thinks first: low, medium, high, xhigh, max

# US dollars per million tokens, in and out, as of November 2026. A new model needs a line here.
PRICES = {
    "claude-opus-5-5": (4, 20),
    "claude-sonnet-5-5": (2, 10),
    "claude-haiku-5-5": (0.10, 0.50),  # five times as much for prompts over 100,000 tokens
}
MONTHLY_BUDGET = 20  # US dollars. scripts/usage.py compares with it; nothing stops at the limit.
for model in (CLAUDE_MODEL, HELPER_MODEL):
    if model not in PRICES:
        raise SystemExit(f"Add the price of {model} to PRICES in config.py.")
