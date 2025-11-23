from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, List


def ensure_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_files(directory: Path, extensions: Iterable[str] | None = None) -> List[Path]:
    ensure_directory(directory)
    items = sorted(p for p in directory.iterdir() if p.is_file())
    if not extensions:
        return items
    normalized = {ext.lower() for ext in extensions}
    return [p for p in items if p.suffix.lower() in normalized]


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def write_text_file(path: Path, content: str) -> None:
    ensure_directory(path.parent)
    path.write_text(content, encoding="utf-8")


def load_json_file(path: Path):
    return json.loads(read_text_file(path))
