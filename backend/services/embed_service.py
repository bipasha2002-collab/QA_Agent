from __future__ import annotations

from functools import lru_cache
from typing import Iterable

import numpy as np

try:
    from sentence_transformers import SentenceTransformer
except ImportError:  # pragma: no cover
    SentenceTransformer = None  # type: ignore

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


class MissingEmbeddingModel(RuntimeError):
    def __init__(self) -> None:
        super().__init__(
            "sentence-transformers is required. Install via `pip install sentence-transformers`."
        )


@lru_cache(maxsize=1)
def _get_model() -> "SentenceTransformer":  # type: ignore[name-defined]
    if SentenceTransformer is None:
        raise MissingEmbeddingModel()
    return SentenceTransformer(MODEL_NAME)


def _ensure_list(texts: Iterable[str]) -> list[str]:
    return [text or "" for text in texts]


def embed_text(text: str) -> np.ndarray:
    model = _get_model()
    vector = model.encode([text or ""], normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vector[0], dtype="float32")


def embed_texts(texts: list[str]) -> np.ndarray:
    if not texts:
        return np.empty((0, get_embedding_dimension()), dtype="float32")
    model = _get_model()
    payload = _ensure_list(texts)
    vectors = model.encode(payload, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vectors, dtype="float32")


@lru_cache(maxsize=1)
def get_embedding_dimension() -> int:
    model = _get_model()
    return int(model.get_sentence_embedding_dimension())
