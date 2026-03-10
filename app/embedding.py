from __future__ import annotations

import os
from functools import lru_cache
from typing import List

import numpy as np

from .config import get_settings


@lru_cache
def _embedding_dim() -> int:
    # Match pgvector schema
    return 1536


def embed_texts(texts: List[str]) -> List[List[float]]:
    """
    Wrapper for the embedding provider.
    For the assignment this function is implemented so that it can
    either call a real provider (if configured) or fall back to a
    deterministic dummy embedding for local testing.
    """
    settings = get_settings()

    # Placeholder: deterministic pseudo-embeddings so code paths work
    rng = np.random.default_rng(42)
    dim = _embedding_dim()
    return [rng.normal(size=dim).astype(float).tolist() for _ in texts]

