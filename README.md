# Enterprise Knowledge RAG Assistant

> **Current Status**: **Milestone 7 Completed — Full FastAPI REST Application & Streamlit Web Interface Active**.  
> The system exposes document ingestion, hybrid retrieval, grounded LLM generation, and citation verification through clean REST API endpoints and an interactive corporate Streamlit web dashboard.

---

## 📌 Project Overview

The **Enterprise Knowledge RAG Assistant** is a production-oriented, modular Retrieval-Augmented Generation (RAG) platform designed to ingest, index, and query organizational document repositories (PDF, DOCX, TXT, MD). The system delivers grounded, factual answers with explicit source citations, supports real-time document upload, and provides an interactive web interface with supporting evidence inspection.

---

## 🛠️ System Architecture & Subsystems

```
                                  ┌─────────────────────────────┐
                                  │   Streamlit Web Interface   │
                                  │       (src/ui/app.py)       │
                                  └──────────────┬──────────────┘
                                                 │ HTTP REST / Multipart
                                                 ▼
                                  ┌─────────────────────────────┐
                                  │     FastAPI Application     │
                                  │      (src/api/app.py)       │
                                  └──────────────┬──────────────┘
                                                 │
                  ┌──────────────────────────────┼──────────────────────────────┐
                  ▼                              ▼                              ▼
      ┌──────────────────────┐        ┌──────────────────────┐        ┌──────────────────────┐
      │ Document Ingestion   │        │   Hybrid Retrieval   │        │ Grounded Generation  │
      │   & Indexing Layer   │        │  & Reranking Engine  │        │   & Citation Engine  │
      │  (src/ingestion/)    │        │   (src/retrieval/)   │        │   (src/generation/)  │
      └──────────┬───────────┘        └──────────┬───────────┘        └──────────┬───────────┘
                 │                               │                               │
                 ▼                               ▼                               ▼
      ┌──────────────────────┐        ┌──────────────────────┐        ┌──────────────────────┐
      │ Qdrant Vector DB     │        │ BM25 Sparse Index    │        │ SQLite Metadata DB   │
      │ (Dense Embeddings)   │        │ (Lexical Search)     │        │ (Manifests & Chunks) │
      └──────────────────────┘        └──────────────────────┘        └──────────────────────┘
```

---

## Persistent local storage on Windows (Stage 2B)

The API now defaults to embedded Qdrant (`QDRANT_MODE=local`), with no Docker or
Qdrant server process. The defaults are deliberately separate from legacy data:

| Setting | Default |
| --- | --- |
| `QDRANT_PATH` | `D:/EnterpriseKnowledgeRAGData/qdrant` |
| `LOCAL_METADATA_PATH` | `D:/EnterpriseKnowledgeRAGData/metadata.db` |

Both paths can be overridden with environment variables. Defaults live outside
the checkout: Windows prefers `D:/EnterpriseKnowledgeRAGData` when D: is available,
otherwise `%LOCALAPPDATA%/EnterpriseKnowledgeRAG`; other systems use
`~/.local/share/enterprise-knowledge-rag`. `RAG_DATA_DIR` can override the root
through the process environment. Relative path overrides resolve against the
checkout root, and `.env` is loaded from that root regardless of the current
working directory. Moving the checkout does not change the default external data
location. No existing storage is moved or migrated automatically.
 Keep the matching pair
together when backing up or restoring, with the API stopped. In local mode,
`QDRANT_URL`, server host/port settings, and legacy `SQLITE_DATABASE_PATH` /
`SQLITE_DB_PATH` do not select API storage. Use `LOCAL_METADATA_PATH` instead.
`QDRANT_MODE=server` explicitly enables the existing server configuration;
`QDRANT_MODE=memory` is an explicit, nonpersistent test option. Opening storage
never silently falls back to memory.

Run only one API process/worker per embedded directory. All API services share
one Qdrant client; shutdown closes it and releases the directory lock. Startup
does not instantiate a generation provider or load an embedding/reranking model.

**Restart recovery:** Qdrant point payloads are the authoritative persisted source
of chunk text. SQLite remains the document/chunk manifest; its schema does not
need a text migration. Startup paginates through Qdrant, validates that each
payload has an actual dense vector, and requires the exact chunk ID/document ID
set to match SQLite's indexed manifests before rebuilding BM25. Missing or
inconsistent storage prevents startup with a recovery error. The six legacy
metadata records are not imported or considered recovered: their original text
and vectors must be obtained from old Qdrant storage or re-uploaded documents.

Mutations and retrieval are serialized inside the API process. Duplicate uploads
are skipped only when persisted chunks and vectors exist; they also refresh the
document's BM25 entries. Reindexing removes stale points and lexical entries.
Deletion removes all three representations. Embedding errors before replacement
preserve an existing index; partial write errors trigger cleanup and a failed
document status. Qdrant and SQLite do not share a transaction: an abrupt crash
between writes may require restoring a matching backup or re-uploading into a
separate empty knowledge base. Startup refuses inconsistent recovered data.

`GET /api/v1/status` reports actual `storage_mode`, `storage_path`, and
`bm25_chunks`, alongside vector and indexed-manifest counts. Incomplete counts,
pending/failed documents or unavailable vector storage report `degraded`.

Stage 2B validated storage independently of an LLM. Hosted generation preparation
and its current validation are described in Stage 2C below. Focused storage tests
use deterministic mock embeddings, temporary SQLite and embedded Qdrant, and do
not download models:

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/integration/test_local_persistence.py -p no:cacheprovider
```

## Hosted generation preparation (Stage 2C)

Gemini is proprietary, not open-weight. The existing HTTP provider now explicitly
supports Gemini's OpenAI-compatible endpoint, without an additional API SDK.
`gemini-3.5-flash-lite` is the documented free-tier candidate. Verify your own
project's current model access and nonzero quota in [AI Studio's limits page](https://aistudio.google.com/rate-limit);
public limits and model discovery do not prove the billing tier of an account.
Do not enable billing. Free-tier submitted content may be used to improve Google
products: use only non-confidential samples for the initial check.

Create a key at [Google AI Studio](https://aistudio.google.com/apikey) and enter it
only in the checkout's gitignored `.env`. Never send a key in chat. Set:

```dotenv
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
LLM_API_BASE=https://generativelanguage.googleapis.com/v1beta/openai
LLM_API_KEY=""
LLM_TIMEOUT_SECONDS=60
```

Replace the empty key locally. The application cannot verify billing status from
an API key; the live-check command requires explicit confirmation that the
project is Free/unbilled. It performs read-only model discovery followed by at
most one tiny, non-confidential generation request, with no automatic retries:

```powershell
.\.venv\Scripts\python.exe -B scripts/check_hosted_llm.py --confirm-free-project
```

Model availability is not assumed if discovery or generation fails. Authentication,
quota, unavailable-model, timeout and network errors use sanitized messages;
response bodies and credential-bearing exception details are not logged. Quota
errors retain HTTP 429 through the generation service.

`MODEL_CACHE_PATH` configures both local models; it defaults to the external data
root's `models` directory. Download only the embedding and reranker weights and
support files (no Ollama model or alternative ONNX/TF weights) with:

```powershell
.\.venv\Scripts\python.exe -B scripts/prepare_models.py
```

The preparation script prints model revisions and measured cache bytes. After
preparation, `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` can be set in the
PowerShell process to validate reuse without further downloads. These flags affect
Hugging Face models, not the hosted Gemini HTTP request. `python-multipart` is
included in both dependency declarations for fresh installs. Stage 2C does not
establish that the full upload-to-hosted-answer flow or VS Code startup works.

Validation on November 27, 2026: both models ran offline using the existing CPU
virtual environment; the full offline suite passed 120 tests. The model cache
contained 183,435,046 bytes (174.937 MiB). Gemini model discovery and one sample
generation returned HTTP 200, with `gemini-3.5-flash-lite` answering `READY`.
The project was identified as Free/unbilled by the user; its numerical account
limits were not inferred from public pricing or independently inspected. No
billing changes, paid resources or document-bearing live requests were made.

## 🚀 Step-by-Step Running Guide

### 1. Environment Configuration
```bash
# Clone repository and create Python 3.13+ virtual environment
python -m venv .venv
.\.venv\Scripts\activate   # Windows

# Install application dependencies in editable mode
pip install -r requirements-dev.txt
pip install -e .

# Configure environment variables
copy .env.example .env
```

### 2. Start Qdrant Vector Database
You can run Qdrant locally via Docker:
```bash
docker run -d --name enterprise_rag_qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant:latest
```

### 3. Start the FastAPI Backend
```bash
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
```
Interactive OpenAPI documentation will be available at: **`http://localhost:8000/docs`**.

### 4. Start the Streamlit Web Application
In a separate terminal window:
```bash
streamlit run src/ui/app.py --server.port 8501
```
Open your browser at: **`http://localhost:8501`**.

---

## 💻 API Endpoints Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/documents/upload` | Upload and index multi-format document (PDF, DOCX, TXT, MD). |
| `GET` | `/api/v1/documents` | List all indexed documents and metadata manifests. |
| `GET` | `/api/v1/documents/{id}` | Get document metadata by ID. |
| `DELETE` | `/api/v1/documents/{id}` | Delete document and purge vector points. |
| `POST` | `/api/v1/query` | Submit natural language query and receive grounded answer + citations. |
| `GET` | `/api/v1/status` | Get operational status, Qdrant connectivity, and document counts. |
| `GET` | `/health` | System liveness probe. |

---

## 🧪 Running Automated Tests

```bash
# Run the complete test suite (94 tests)
pytest -v

# Run with test coverage report
pytest --cov=src --cov-report=term-missing
```

---

## 🐳 Docker Deployment

To launch the complete multi-service stack with a single command:
```bash
docker compose up --build -d
```
- **FastAPI Backend**: `http://localhost:8000` (Docs: `http://localhost:8000/docs`)
- **Streamlit Web UI**: `http://localhost:8501`
- **Qdrant Vector DB**: `http://localhost:6333/dashboard`

---

## 📂 Source of Truth Documentation

- **[`PROJECT_SPEC.md`](PROJECT_SPEC.md)**: Detailed functional and non-functional requirements.
- **[`ARCHITECTURE.md`](ARCHITECTURE.md)**: System design, component boundaries, and sequence diagrams.
- **[`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md)**: Phased, milestone-based implementation roadmap.
- **[`DECISIONS.md`](DECISIONS.md)**: Architectural Decision Records (ADRs) and design rationale.
- **[`LEARNING_NOTES.md`](LEARNING_NOTES.md)**: Implementation-specific technical insights and empirical findings.
