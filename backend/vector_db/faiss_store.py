from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List

import faiss  # type: ignore
import numpy as np

from utils.file_reader import ensure_directory


class VectorStore:
    """Persistence wrapper around a FAISS cosine-similarity index."""

    def __init__(self, dimension: int, store_dir: Path):
        self.dimension = dimension
        self.store_dir = ensure_directory(store_dir)
        self.index_path = self.store_dir / "index.faiss"
        self.meta_path = self.store_dir / "metadata.json"
        self.index = faiss.IndexFlatIP(self.dimension)
        self.metadata: List[dict[str, Any]] = []
        if self.index_path.exists() and self.meta_path.exists():
            self._load()

    def _load(self) -> None:
        self.index = faiss.read_index(str(self.index_path))
        self.metadata = json.loads(self.meta_path.read_text(encoding="utf-8"))

    def _persist(self) -> None:
        faiss.write_index(self.index, str(self.index_path))
        self.meta_path.write_text(json.dumps(self.metadata, indent=2), encoding="utf-8")

    def add(self, vectors: np.ndarray, metadata: List[dict[str, Any]]) -> None:
        if vectors.size == 0:
            return
        if vectors.shape[1] != self.dimension:
            raise ValueError("Vector dimension mismatch")
        normalized = self._normalize(vectors)
        self.index.add(normalized)
        self.metadata.extend(metadata)
        self._persist()

    def search(self, query: np.ndarray, k: int = 5) -> List[dict[str, Any]]:
        if self.index.ntotal == 0:
            return []
        q = self._normalize(query.reshape(1, -1))
        scores, indices = self.index.search(q, min(k, self.index.ntotal))
        matches: List[dict[str, Any]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            meta = self.metadata[idx].copy()
            meta["score"] = float(score)
            matches.append(meta)
        return matches

    def stats(self) -> dict[str, Any]:
        return {"dimension": self.dimension, "vectors": int(self.index.ntotal)}

    @staticmethod
    def _normalize(vectors: np.ndarray) -> np.ndarray:
        faiss.normalize_L2(vectors)
        return vectors


def get_vector_store(dimension: int, store_dir: Path) -> VectorStore:
    return VectorStore(dimension, store_dir)
