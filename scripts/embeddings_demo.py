"""Embeddings by hand: embed a few sentences and rank them against queries.

Run with: uv run python scripts/embeddings_demo.py

Compares two ways of scoring a sentence against a query:
- cosine similarity of embedding vectors (meaning)
- word overlap (keywords), as a stand-in for keyword search
"""

import os
import re

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")

# bge models are trained to put this instruction in front of search queries (not documents).
# Try removing it and see how the rankings shift.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

SENTENCES = [
    # Paraphrase pairs: same meaning, different words
    "Team members can take as much paid time off as they need.",
    "There is no fixed limit on vacation days for employees.",
    "Expenses must be submitted within 90 days of purchase.",
    "You have three months to file a reimbursement claim.",
    # Keyword overlap, different meaning
    "The release branch is cut on the third Monday of each month.",
    "Managers should not cut a team member off during a one-on-one.",
    "Our stock is traded on the Nasdaq under the ticker GTLB.",
    "Keep the office kitchen stocked with coffee and snacks.",
    # Unrelated
    "Interviews follow a structured scorecard for each candidate.",
    "All company communication defaults to being public.",
    "The legal team reviews every customer contract over $100k.",
    "Merge requests need approval from a code owner.",
]

QUERIES = [
    "How many vacation days do I get?",          # paraphrase: few shared words
    "deadline for getting reimbursed",           # paraphrase: no shared words
    "when is the stock cut",                     # keyword trap: "stock" and "cut" both mislead
    "GTLB",                                      # exact ticker: keywords win, embeddings may blur
]


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def keyword_score(query: str, sentence: str) -> float:
    """Share of query words that appear in the sentence."""
    q = words(query)
    return len(q & words(sentence)) / len(q)


def cosine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Cosine similarity: dot product of the vectors divided by their lengths.

    `a` is one vector, `b` is a matrix of vectors (one per row).
    """
    return (b @ a) / (np.linalg.norm(b, axis=1) * np.linalg.norm(a))


def main() -> None:
    model = SentenceTransformer(MODEL_NAME)
    doc_vectors = model.encode(SENTENCES)
    print(f"Model: {MODEL_NAME}")
    print(f"Vector length: {doc_vectors.shape[1]}, max input tokens: {model.max_seq_length}\n")

    for query in QUERIES:
        q_vector = model.encode(QUERY_PREFIX + query)
        sims = cosine(q_vector, doc_vectors)
        print(f"Query: {query!r}")
        print(f"  {'cosine':>6}  {'keyword':>7}  sentence")
        for i in np.argsort(-sims)[:4]:
            print(f"  {sims[i]:6.3f}  {keyword_score(query, SENTENCES[i]):7.2f}  {SENTENCES[i]}")
        print()


if __name__ == "__main__":
    main()
