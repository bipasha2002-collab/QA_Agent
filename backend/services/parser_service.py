from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Iterable, List, Tuple

from utils.file_reader import ensure_directory, list_files, read_text_file, write_text_file

try:  # Optional dependency for MIME detection
    import magic  # type: ignore
except ImportError:  # pragma: no cover
    magic = None  # type: ignore

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None  # type: ignore

LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS_DIR = ensure_directory(PROJECT_ROOT / "documents")
HTML_DIR = ensure_directory(PROJECT_ROOT / "html")

TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
JSON_EXTENSIONS = {".json"}


class MissingDependencyError(RuntimeError):
    pass


def save_document(filename: str, content: bytes) -> Path:
    path = DOCUMENTS_DIR / filename
    ensure_directory(path.parent)
    path.write_bytes(content)
    return path


def save_html(filename: str, content: bytes) -> Path:
    path = HTML_DIR / filename
    ensure_directory(path.parent)
    path.write_bytes(content)
    return path


def list_available_documents() -> List[Path]:
    return list_files(DOCUMENTS_DIR)


def _detect_mime(path: Path) -> str:
    if magic is None:
        return path.suffix
    try:
        detected = magic.from_file(str(path), mime=True)
        return detected or path.suffix
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Unable to detect MIME for %s (%s)", path.name, exc)
        return path.suffix


def _clean_text(payload: str) -> str:
    payload = payload.replace("\u0000", " ")
    payload = re.sub(r"\s+", " ", payload)
    return payload.strip()


def _parse_pdf(path: Path) -> str:
    if fitz is None:
        raise MissingDependencyError("PyMuPDF is required for PDF parsing. Install via `pip install pymupdf`.")
    chunks: List[str] = []
    with fitz.open(path) as document:  # type: ignore[arg-type]
        for page in document:
            chunks.append(page.get_text("text"))
    return _clean_text(" ".join(chunks))


def _parse_json(path: Path) -> str:
    raw = json.loads(read_text_file(path))
    return _clean_text(json.dumps(raw, indent=2))


def _parse_text(path: Path) -> str:
    return _clean_text(read_text_file(path))


def _parse_file(path: Path) -> str:
    mime = _detect_mime(path)
    suffix = path.suffix.lower()
    if "pdf" in mime or suffix == ".pdf":
        return _parse_pdf(path)
    if suffix in JSON_EXTENSIONS or "json" in mime:
        return _parse_json(path)
    if suffix in TEXT_EXTENSIONS or "text" in mime or "markdown" in mime:
        return _parse_text(path)
    LOGGER.warning("Unknown file type for %s; attempting UTF-8 read", path.name)
    return _parse_text(path)


def load_documents(document_names: Iterable[str] | None = None) -> List[Tuple[str, str]]:
    if document_names:
        targets = [DOCUMENTS_DIR / name for name in document_names]
    else:
        targets = list_available_documents()
    payloads: List[Tuple[str, str]] = []
    for path in targets:
        if not path.exists():
            LOGGER.warning("Document %s not found; skipping", path.name)
            continue
        payloads.append((path.name, _parse_file(path)))
    if not payloads:
        raise FileNotFoundError("No documents available to parse.")
    return payloads


def parse_html(filename: str) -> str:
    path = HTML_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"{filename} not found in html directory")
    return read_text_file(path)


def write_checkout_placeholder(content: str = "") -> Path:
    path = HTML_DIR / "checkout.html"
    write_text_file(path, content)
    return path
