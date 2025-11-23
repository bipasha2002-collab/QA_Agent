from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Sequence

import numpy as np

from backend.services import parser_service
from backend.services.embed_service import embed_text, embed_texts, get_embedding_dimension
from backend.vector_db.faiss_store import get_vector_store
from utils.chunker import chunk_text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
VECTOR_DB_DIR = PROJECT_ROOT / "vector_db" / "store"

DEFAULT_SCENARIOS = (
    "Baseline checkout completes successfully",
    "Discounted express checkout",
    "Validation errors block payment",
)
STEP_KEYWORDS = ("enter", "select", "click", "verify", "ensure", "observe", "confirm")
EXPECTED_KEYWORDS = ("should", "must", "expected", "success", "error", "message", "result")


def _prepare_chunks(document_names: Iterable[str] | None = None) -> List[dict]:
    dataset: List[dict] = []
    for document_name, content in parser_service.load_documents(document_names):
        for idx, chunk in enumerate(chunk_text(content)):
            text = chunk.strip()
            if not text:
                continue
            dataset.append({
                "document": document_name,
                "chunk_id": idx,
                "content": text,
            })
    if not dataset:
        raise FileNotFoundError("No content available to index.")
    return dataset


def _embed_chunks(chunks: Sequence[dict]) -> np.ndarray:
    texts = [item["content"] for item in chunks]
    return embed_texts(texts)


def build_knowledge_base(document_names: Iterable[str] | None = None) -> dict[str, int]:
    chunks = _prepare_chunks(document_names)
    embeddings = _embed_chunks(chunks)
    dimension = get_embedding_dimension()
    store = get_vector_store(dimension, VECTOR_DB_DIR)
    metadata = [
        {
            "document": item["document"],
            "chunk_id": item["chunk_id"],
            "text": item["content"],
        }
        for item in chunks
    ]
    store.add(embeddings, metadata)
    stats = store.stats()
    return {
        "documents_indexed": len({item["document"] for item in chunks}),
        "chunks_indexed": len(chunks),
        "vectors_indexed": stats["vectors"],
        "embedding_dimension": stats["dimension"],
    }


def _query_store(question: str, k: int = 5) -> List[dict]:
    dimension = get_embedding_dimension()
    store = get_vector_store(dimension, VECTOR_DB_DIR)
    query_vector = embed_text(question)
    return store.search(query_vector, k=k)


def _candidate_lines(chunks: Sequence[str]) -> List[str]:
    candidates: List[str] = []
    for chunk in chunks:
        parts = [segment.strip(" -\t") for segment in chunk.split("\n")]
        candidates.extend([part for part in parts if part])
    return candidates


def _extract_steps(chunks: Sequence[str], max_steps: int = 5) -> List[str]:
    candidates = _candidate_lines(chunks)
    steps: List[str] = []
    for line in candidates:
        normalized = line.lower()
        if any(keyword in normalized for keyword in STEP_KEYWORDS) or len(line.split()) >= 6:
            steps.append(line)
        if len(steps) >= max_steps:
            break
    return steps or [
        "Open checkout page and review cart summary.",
        "Fill in required customer details and shipping preference.",
        "Submit order and validate success banner.",
    ]


def _extract_expected(chunks: Sequence[str], scenario: str) -> str:
    for line in _candidate_lines(chunks):
        normalized = line.lower()
        if any(keyword in normalized for keyword in EXPECTED_KEYWORDS):
            return line
    return f"User should complete '{scenario}' without errors and see success confirmation."


def _format_grounding(matches: Sequence[dict]) -> List[dict]:
    payload: List[dict] = []
    for match in matches:
        payload.append(
            {
                "document": match.get("document"),
                "chunk_id": match.get("chunk_id"),
                "score": match.get("score"),
            }
        )
    return payload


def _ensure_scenarios(feature: str, scenarios: Iterable[str] | None) -> List[str]:
    labels = [item.strip() for item in (scenarios or []) if item and item.strip()]
    if labels:
        return labels
    if feature:
        return [f"{feature} - {label}" for label in DEFAULT_SCENARIOS]
    return list(DEFAULT_SCENARIOS)


def _default_case(idx: int, scenario: str, feature: str, user_role: str) -> dict:
    persona = user_role.title() or "User"
    test_id = f"TC-{idx:03}"
    return {
        "Test_ID": test_id,
        "Scenario": scenario,
        "Steps": [
            f"{persona} reviews documentation for {feature or 'checkout experience'}.",
            "Populate checkout form with valid data.",
            "Confirm payment result matches expectation.",
        ],
        "Expected_Result": f"{persona} completes '{scenario}' successfully.",
        "Grounded_In": [],
    }


def generate_rule_based_test_cases(
    *,
    feature: str,
    user_role: str,
    scenarios: Iterable[str] | None,
    top_k: int = 4,
) -> List[dict]:
    scenario_labels = _ensure_scenarios(feature, scenarios)
    cases: List[dict] = []
    for idx, scenario in enumerate(scenario_labels, start=1):
        matches = _query_store(f"{feature} :: {scenario} :: {user_role}", k=top_k)
        chunk_texts = [match.get("text", "") for match in matches if match.get("text")]
        if chunk_texts:
            steps = _extract_steps(chunk_texts)
            expected = _extract_expected(chunk_texts, scenario)
            grounded = _format_grounding(matches)
            test_case = {
                "Test_ID": f"TC-{idx:03}",
                "Scenario": scenario,
                "Steps": steps,
                "Expected_Result": expected,
                "Grounded_In": grounded,
            }
        else:
            test_case = _default_case(idx, scenario, feature, user_role)
        cases.append(test_case)
    return cases
