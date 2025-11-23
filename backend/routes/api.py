from __future__ import annotations

import base64
from typing import Any, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, validator

from backend.services import parser_service, rag_service, selenium_service

router = APIRouter(prefix="/api", tags=["qa-agent"])


class DocumentPayload(BaseModel):
    filename: str = Field(..., description="Original document name")
    content: str = Field(..., description="File contents (UTF-8 text or base64)")
    encoding: str = Field("utf-8", description="Encoding of content: 'utf-8' or 'base64'")

    @validator("encoding")
    def validate_encoding(cls, value: str) -> str:
        normalized = value.lower()
        if normalized not in {"utf-8", "base64"}:
            raise ValueError("encoding must be 'utf-8' or 'base64'")
        return normalized


class UploadDocsRequest(BaseModel):
    documents: List[DocumentPayload]


class UploadHTMLRequest(BaseModel):
    filename: str
    content: str


class BuildKBRequest(BaseModel):
    documents: Optional[List[str]] = Field(None, description="Subset of document filenames to ingest")


class TestCaseRequest(BaseModel):
    feature: str
    user_role: str = "customer"
    scenarios: Optional[List[str]] = None


class SeleniumScriptRequest(BaseModel):
    test_case: dict[str, Any]


@router.post("/upload_docs")
def upload_documents(payload: UploadDocsRequest) -> dict[str, Any]:
    if not payload.documents:
        raise HTTPException(status_code=400, detail="No documents supplied")

    saved: List[str] = []
    for doc in payload.documents:
        content_bytes = (
            base64.b64decode(doc.content.encode("utf-8"))
            if doc.encoding == "base64"
            else doc.content.encode("utf-8", errors="ignore")
        )
        parser_service.save_document(doc.filename, content_bytes)
        saved.append(doc.filename)

    return {"documents_received": len(saved), "filenames": saved}


@router.post("/upload_html")
def upload_checkout_html(payload: UploadHTMLRequest) -> dict[str, Any]:
    path = parser_service.save_html(payload.filename, payload.content.encode("utf-8"))
    return {"filename": payload.filename, "path": str(path)}


@router.post("/build_kb")
def build_knowledge_base(payload: BuildKBRequest) -> dict[str, Any]:
    stats = rag_service.build_knowledge_base(payload.documents)
    return stats


@router.post("/generate_test_cases")
def generate_test_cases(payload: TestCaseRequest) -> dict[str, Any]:
    cases = rag_service.generate_rule_based_test_cases(
        feature=payload.feature,
        user_role=payload.user_role,
        scenarios=payload.scenarios,
    )
    return {"test_cases": cases}


@router.post("/generate_selenium_script")
def generate_selenium_script(payload: SeleniumScriptRequest) -> dict[str, Any]:
    try:
        script = selenium_service.generate_selenium_script(payload.test_case)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"script": script}
