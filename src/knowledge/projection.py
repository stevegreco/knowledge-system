"""Flatten the vectors (384 dimensions or more) to 2D, so they can be drawn.

PCA finds the two directions along which the vectors vary most and keeps only
the position along those. Everything else is thrown away, so two points that
look close on the map can be far apart in reality.
"""

from dataclasses import dataclass

import numpy as np
import psycopg


@dataclass
class Projection:
    center: np.ndarray
    axes: np.ndarray  # dimensions x 2
    variance_kept: float  # share of the total spread that survives in 2D
    chunk_ids: list[int]
    labels: list[str]
    points: np.ndarray  # one x, y per chunk

    def project(self, vectors: np.ndarray) -> np.ndarray:
        return (vectors - self.center) @ self.axes


_cache: dict[tuple, Projection] = {}


def current_projection(conn: psycopg.Connection) -> Projection:
    """Takes about a second, so it's only recomputed after an ingest run, the only thing that changes chunks.

    ingest_runs is tiny, so checking it costs nothing, unlike counting the chunks on every search.
    """
    version = conn.execute("SELECT max(id), max(finished_at) FROM ingest_runs").fetchone()
    if version not in _cache:
        _cache.clear()
        _cache[version] = build(conn)
    return _cache[version]


def build(conn: psycopg.Connection) -> Projection:
    rows = conn.execute("SELECT id, section_path, embedding FROM chunks ORDER BY id").fetchall()
    ids, labels, embeddings = zip(*rows)
    vectors = np.array([e.to_numpy() for e in embeddings])
    center = vectors.mean(axis=0)
    # Eigenvectors of the covariance matrix are the directions of spread, smallest first.
    spread, directions = np.linalg.eigh(np.cov(vectors - center, rowvar=False))
    axes = directions[:, [-1, -2]]
    kept = float(spread[-2:].sum() / spread.sum())
    return Projection(center, axes, kept, list(ids), list(labels), (vectors - center) @ axes)
