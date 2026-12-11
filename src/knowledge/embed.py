"""The embedding model: local (sentence-transformers) or hosted (Voyage). EMBEDDING_MODEL in config.py decides.

Nothing outside this module knows which one it is. Both return unit-length vectors.
"""

import os
import time
from functools import cache

import httpx2
import numpy as np

from knowledge import usage
from knowledge.claude import ServiceError
from knowledge.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, LOCAL_MODEL, QUERY_PREFIX, VOYAGE, VOYAGE_URL

VOYAGE_BATCH = 100  # texts per request. voyage-4-large takes at most 120,000 tokens at once, and a chunk is about 500.


@cache
def model():
    from sentence_transformers import SentenceTransformer  # slow import, so only when needed

    return SentenceTransformer(LOCAL_MODEL)


def token_spans(text: str) -> list[tuple[int, int]]:
    """Start and end character of each token. Its length is the token count.

    Always the local tokenizer, so that a hosted model gets exactly the same chunks and a comparison is fair.
    """
    encoded = model().tokenizer(
        text, add_special_tokens=False, return_offsets_mapping=True, verbose=False
    )
    return encoded["offset_mapping"]


def embed_passages(texts: list[str]) -> np.ndarray:
    """One unit-length vector per row."""
    if VOYAGE:
        batches = [texts[i : i + VOYAGE_BATCH] for i in range(0, len(texts), VOYAGE_BATCH)]
        return np.concatenate([voyage(batch, "document") for batch in batches])
    return model().encode(texts, normalize_embeddings=True, show_progress_bar=False)


def embed_query(question: str) -> np.ndarray:
    return embed_queries([question])[0]


def embed_queries(questions: list[str]) -> np.ndarray:
    """One request for several wordings of a question, rather than one each."""
    if VOYAGE:
        return voyage(questions, "query")
    return model().encode([QUERY_PREFIX + q for q in questions], normalize_embeddings=True, show_progress_bar=False)


def voyage(texts: list[str], input_type: str) -> np.ndarray:
    """One request. `input_type` does what QUERY_PREFIX does for bge: Voyage adds its own prefix to each kind."""
    started = time.perf_counter()
    elapsed = lambda: (time.perf_counter() - started) * 1000
    try:
        response = httpx2.post(
            VOYAGE_URL,
            headers={"Authorization": f"Bearer {os.environ.get('VOYAGE_API_KEY', '')}"},
            json={
                "model": EMBEDDING_MODEL,
                "input": texts,
                "input_type": input_type,
                "output_dimension": EMBEDDING_DIMENSIONS,
                "truncation": False,  # fail instead of silently dropping the end of a text
            },
            timeout=60,
        )
    except httpx2.HTTPError as error:
        usage.record_embedding(EMBEDDING_MODEL, elapsed(), error=type(error).__name__)
        raise ServiceError("The Voyage API could not be reached.") from error
    if response.status_code != 200:
        usage.record_embedding(EMBEDDING_MODEL, elapsed(), error=f"HTTP {response.status_code}")
        raise ServiceError(f"The Voyage API returned an error ({response.status_code}): {response.text}")
    reply = response.json()
    usage.record_embedding(EMBEDDING_MODEL, elapsed(), reply["usage"]["total_tokens"])
    return np.array([row["embedding"] for row in reply["data"]], dtype=np.float32)
