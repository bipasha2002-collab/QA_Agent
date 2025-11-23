from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List

DEFAULT_CHUNK_SIZE = 800
DEFAULT_OVERLAP = 120
DEFAULT_SEPARATORS = ("\n\n", "\n", " ", "")


@dataclass
class RecursiveCharacterTextSplitter:
    """Lightweight recursive splitter inspired by LangChain."""

    chunk_size: int = DEFAULT_CHUNK_SIZE
    chunk_overlap: int = DEFAULT_OVERLAP
    separators: Iterable[str] = DEFAULT_SEPARATORS

    def __post_init__(self) -> None:
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        self.separators = tuple(self.separators)

    def split_text(self, text: str) -> List[str]:
        if not text:
            return []
        splits = self._split_recursive(text, list(self.separators))
        return self._merge_splits(splits)

    def _split_recursive(self, text: str, separators: List[str]) -> List[str]:
        if len(text) <= self.chunk_size or not separators:
            return [text]
        current = separators[0]
        remainder = separators[1:]
        parts = text.split(current) if current else list(text)
        if len(parts) == 1 and remainder:
            return self._split_recursive(text, remainder)
        fragments: List[str] = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if len(part) <= self.chunk_size:
                fragments.append(part)
            else:
                fragments.extend(self._split_recursive(part, remainder))
        return fragments

    def _merge_splits(self, splits: List[str]) -> List[str]:
        documents: List[str] = []
        buffer: List[str] = []
        total = 0
        for split in splits:
            split = split.strip()
            if not split:
                continue
            if total + len(split) > self.chunk_size and buffer:
                documents.append(" ".join(buffer).strip())
                while buffer and total > self.chunk_overlap:
                    removed = buffer.pop(0)
                    total -= len(removed)
            buffer.append(split)
            total += len(split)
        if buffer:
            documents.append(" ".join(buffer).strip())
        return documents


def chunk_text(
    text: str,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
    separators: Iterable[str] | None = None,
) -> List[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        separators=separators or DEFAULT_SEPARATORS,
    )
    return splitter.split_text(text)
