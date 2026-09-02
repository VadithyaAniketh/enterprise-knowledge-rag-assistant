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
