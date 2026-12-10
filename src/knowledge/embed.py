"""The embedding model. The only module that imports sentence-transformers."""

from functools import cache

import numpy as np

from knowledge.config import EMBEDDING_MODEL, QUERY_PREFIX


@cache
def model():
    from sentence_transformers import SentenceTransformer  # slow import, so only when needed

    return SentenceTransformer(EMBEDDING_MODEL)


def token_spans(text: str) -> list[tuple[int, int]]:
    """Start and end character of each token. Its length is the token count."""
    encoded = model().tokenizer(
        text, add_special_tokens=False, return_offsets_mapping=True, verbose=False
    )
    return encoded["offset_mapping"]


def embed_passages(texts: list[str]) -> np.ndarray:
    """One unit-length vector per row."""
    return model().encode(texts, normalize_embeddings=True, show_progress_bar=False)


def embed_query(question: str) -> np.ndarray:
    return model().encode(QUERY_PREFIX + question, normalize_embeddings=True)
