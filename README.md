# Autonomous QA Agent

End-to-end Retrieval Augmented Generation (RAG) workflow that ingests product documentation, builds a FAISS-backed knowledge base, creates deterministic test cases, and produces Selenium scripts that validate the bundled `checkout.html` experience. The project pairs a FastAPI backend with a Streamlit dashboard so QA teams can experiment with automated coverage.

## Features
- **Document ingestion** for `.md`, `.txt`, `.json`, and `.pdf` via python-magic + PyMuPDF.
- **Recursive text chunking** (LangChain-style splitter) to preserve semantic windows.
- **Embeddings** using `sentence-transformers/all-MiniLM-L6-v2` with FAISS cosine index.
- **Rule-based RAG test cases** that ground steps/expectations in retrieved chunks (no external LLM required).
- **Selenium script generator** that parses `html/checkout.html` selectors directly and emits runnable WebDriver code.
- **Streamlit UI** for uploads, KB builds, test-case inspection, and script downloads.

## Project Structure
```
qa_agent/
├── backend/
│   ├── main.py                 # FastAPI app entrypoint
│   ├── routes/api.py           # REST endpoints
│   ├── services/
│   │   ├── parser_service.py   # File ingestion + parsing helpers
│   │   ├── embed_service.py    # SentenceTransformer utilities
│   │   ├── rag_service.py      # Chunking, FAISS ingest, rule-based cases
│   │   └── selenium_service.py # checkout.html parsing + script writer
│   └── vector_db/faiss_store.py
├── frontend/app.py             # Streamlit dashboard
├── utils/
│   ├── chunker.py              # RecursiveCharacterTextSplitter
│   └── file_reader.py          # File IO helpers
├── documents/                  # Sample support docs for ingestion
├── html/checkout.html          # Target UI referenced by Selenium
├── selenium_scripts/           # Output directory for generated scripts
└── requirements.txt
```

## Prerequisites
- Python 3.11+
- pip / virtualenv
- System libraries: `libmagic`, `libgl1`, `libglib2.0-0` (for PyMuPDF + Streamlit rendering)
- Google Chrome + matching `chromedriver` if you plan to execute generated Selenium scripts locally.

## Setup
```bash
git clone https://github.com/bipasha2002-collab/QA_Agent.git
cd QA_Agent/qa_agent
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the Apps
Open two terminals inside the virtual environment:

### Backend (FastAPI)
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### Frontend (Streamlit)
```bash
streamlit run frontend/app.py --server.port 8501
```

Set `QA_AGENT_API_URL` if the backend runs on a non-default address (defaults to `http://localhost:8000/api`).

## Streamlit Workflow
1. **Upload Support Docs** – Select Markdown/Text/JSON/PDF to ingest.
2. **Upload checkout.html** – Provide the HTML file that Selenium should target.
3. **Build Knowledge Base** – Embeds and indexes the uploaded docs.
4. **Generate Test Cases** – Enter a feature description to get deterministic, grounded cases.
5. **Generate Selenium Script** – Pick a case, request a script, and copy/download the Python file.

## API Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/upload_docs` | Ingest base64/UTF-8 documents into `documents/`. |
| POST | `/api/upload_html` | Store `checkout.html` variants under `html/`. |
| POST | `/api/build_kb` | Chunk + embed documents and load FAISS index. |
| POST | `/api/generate_test_cases` | Deterministic rule-based test cases. |
| POST | `/api/generate_selenium_script` | Produce Selenium WebDriver script grounded in selected case. |

## Selenium Output
Scripts reference the bundled checkout page, fill form fields, apply discounts, select shipping/payment radios, and assert the success banner with `WebDriverWait`. Place generated files into `selenium_scripts/` (or download from Streamlit) and run with `pytest`/`unittest` after ensuring `chromedriver` is installed.

## Next Steps
- Extend `documents/` with your own specs to generate richer cases.
- Swap the deterministic generator for an LLM-backed approach if desired.
- Wire up CI to run lint/tests and validate Selenium artifacts.
