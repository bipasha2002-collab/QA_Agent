from __future__ import annotations

import base64
import os
from typing import Iterable, List

import requests
import streamlit as st

DEFAULT_API_BASE = "http://localhost:8000/api"
API_BASE = os.getenv("QA_AGENT_API_URL", DEFAULT_API_BASE)


def _post(path: str, payload: dict) -> dict | None:
    try:
        response = requests.post(f"{API_BASE}{path}", json=payload, timeout=60)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        st.error(f"Request failed: {exc}")
        return None


def upload_documents(files: Iterable[st.runtime.uploaded_file_manager.UploadedFile]) -> None:
    documents: List[dict] = []
    for file in files:
        content = base64.b64encode(file.getvalue()).decode("utf-8")
        documents.append({"filename": file.name, "content": content, "encoding": "base64"})
    if not documents:
        st.warning("Select at least one document to upload.")
        return
    data = {"documents": documents}
    result = _post("/upload_docs", data)
    if result:
        st.success(f"Uploaded {result['documents_received']} documents")


def upload_checkout_html(file: st.runtime.uploaded_file_manager.UploadedFile | None) -> None:
    if file is None:
        st.warning("Select a checkout.html file first.")
        return
    payload = {"filename": file.name, "content": file.getvalue().decode("utf-8", errors="ignore")}
    result = _post("/upload_html", payload)
    if result:
        st.success(f"Stored {result['filename']}")


def build_kb(doc_filter: str) -> None:
    documents = [name.strip() for name in doc_filter.split(",") if name.strip()]
    payload = {"documents": documents or None}
    result = _post("/build_kb", payload)
    if result:
        st.success("Knowledge Base Built")
        st.json(result)


def generate_test_cases(query: str) -> None:
    if not query.strip():
        st.warning("Enter a feature or query description.")
        return
    payload = {"feature": query.strip(), "user_role": "customer", "scenarios": None}
    result = _post("/generate_test_cases", payload)
    if result:
        cases = result.get("test_cases", [])
        if cases:
            st.session_state.test_cases = cases
            st.success(f"Generated {len(cases)} test cases")
            st.json(cases)
        else:
            st.info("No test cases returned.")


def generate_selenium_script() -> None:
    cases = st.session_state.get("test_cases", [])
    if not cases:
        st.warning("Generate test cases first.")
        return
    labels = [f"{case.get('Test_ID')} - {case.get('Scenario')}" for case in cases]
    selection = st.selectbox("Select a test case", labels)
    index = labels.index(selection) if selection in labels else 0
    case = cases[index]
    if st.button("Generate Selenium Script", use_container_width=True):
        payload = {"test_case": case}
        result = _post("/generate_selenium_script", payload)
        if result:
            script = result.get("script")
            if script:
                st.code(script, language="python")
            else:
                st.info("Backend returned no script")


def render_header() -> None:
    st.set_page_config(page_title="QA Agent", layout="wide")
    st.title("QA Agent Dashboard")
    st.caption("Upload docs, build a knowledge base, generate test cases, and export Selenium scripts.")


def main() -> None:
    if "test_cases" not in st.session_state:
        st.session_state.test_cases = []

    render_header()

    st.header("Upload Support Docs")
    doc_files = st.file_uploader(
        "Select documents (MD, TXT, JSON, PDF)",
        type=["md", "markdown", "txt", "json", "pdf"],
        accept_multiple_files=True,
    )
    if st.button("Upload Documents", use_container_width=True):
        upload_documents(doc_files or [])

    st.divider()

    st.header("Upload checkout.html")
    checkout_file = st.file_uploader("Choose checkout.html", type=["html"], key="checkout_file")
    if st.button("Upload checkout.html", use_container_width=True):
        upload_checkout_html(checkout_file)

    st.divider()

    st.header("Build Knowledge Base")
    doc_filter = st.text_input("Optional document filter (comma-separated names)")
    if st.button("Build Knowledge Base", use_container_width=True):
        build_kb(doc_filter)

    st.divider()

    st.header("Generate Test Cases")
    query = st.text_input("Describe the feature or scenario")
    if st.button("Generate Test Cases", use_container_width=True):
        generate_test_cases(query)

    st.divider()

    st.header("Generate Selenium Script")
    if not st.session_state.test_cases:
        st.info("Generate test cases to enable Selenium script generation.")
    else:
        generate_selenium_script()


if __name__ == "__main__":
    main()
