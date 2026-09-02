# Implementation Plan: Enterprise Knowledge RAG Assistant

This implementation plan outlines the ordered, incremental milestones for engineering the **Enterprise Knowledge RAG Assistant**. Each milestone builds systematically upon verified foundations following test-driven and loop-based engineering practices.

---

## Milestone 1: Environment & Project Foundation `[COMPLETED]`

- **Objective**: Establish the repository, version control, project documentation, directory layout, and virtual environment configuration.
- **Scope**:
  - Initialized Git repository with `.gitignore`.
  - Authored core engineering specifications (`PROJECT_SPEC.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `DECISIONS.md`, `LEARNING_NOTES.md`, `README.md`).
- **Validation Criteria**:
  - `git status` verifies clean tracking of documentation files and `.gitignore`.
  - Zero hardcoded secrets, no unapproved packages or files.
- **Status**: Completed.

---

## Milestone 2: Project Runtime & Application Foundation `[COMPLETED]`

- **Objective**: Establish the maintainable Python application foundation, dependency management, environment configuration, logging, exceptions, minimal FastAPI backend, minimal Streamlit frontend, Docker foundation, and Pytest suite.
- **Scope**:
  - Scaffolding of modular directories (`src/core/`, `src/api/`, `src/ingestion/`, `src/storage/`, `src/retrieval/`, `src/generation/`, `src/ui/`, `src/utils/`).
  - Centralized settings using `pydantic-settings` with `.env.example` template.
  - Custom exception hierarchy (`AppError` and specialized subclasses).
  - Structured standard library logging (`src/core/logging.py`).
  - Minimal FastAPI application with `/health` and `/api/v1/health` endpoints, CORS, lifespan, and global exception handlers.
  - Minimal Streamlit dashboard connected to FastAPI health endpoint.
  - Pytest unit and integration test suite.
  - Containerization foundation (`Dockerfile.api`, `Dockerfile.ui`, `docker-compose.yml`).
- **Validation Criteria**:
  - 10/10 Pytest tests passing cleanly.
  - FastAPI starts and responds 200 OK to `/health` and `/api/v1/health`.
  - Streamlit starts and responds 200 OK with rendered status metrics.
  - `docker compose config` passes syntax and structure validation.
- **Status**: Completed.

---

## Milestone 3: Document Ingestion, Normalization & Chunking `[COMPLETED]`

- **Objective**: Build robust parsers and normalization logic for multi-format documents (PDF, DOCX, TXT, MD) with intelligent chunking and metadata preservation.
- **Scope**:
  - Reliable format detection with magic-byte / container integrity verification (`src/ingestion/detector.py`).
  - Dedicated parsers (`PDFParser`, `DOCXParser`, `TXTParser`, `MarkdownParser`).
  - Non-destructive text normalization (`src/ingestion/normalizer.py`).
  - Structure-aware recursive chunker with sliding window overlap and deterministic SHA-256 chunk IDs (`src/ingestion/chunker.py`).
  - High-level pipeline orchestrator (`src/ingestion/pipeline.py`).
  - Synthetic test fixtures for all four document formats (`tests/fixtures/documents/`).
  - Comprehensive unit test suite (`tests/unit/test_ingestion.py`).
- **Validation Criteria**:
  - 31/31 Pytest tests passing cleanly.
  - All 4 sample formats successfully processed into normalized `ProcessedDocument` objects.
  - Deterministic chunk IDs and metadata preservation verified.
- **Status**: Completed.

---

## Milestone 4: Embedding Generation & Qdrant Storage & SQLite Metadata `[COMPLETED]`

- **Objective**: Connect the processed document/chunk pipeline to Hugging Face embeddings, Qdrant vector database, and SQLite metadata storage.
- **Scope**:
  - Embedding service abstraction with SentenceTransformers (`sentence-transformers/all-MiniLM-L6-v2`) supporting batch encoding, lazy model loading, and dynamic dimension reflection (`src/storage/embeddings.py`).
  - Qdrant storage adapter managing collection lifecycles (Cosine distance), UUIDv5 point ID generation from chunk IDs, vector upserts with rich metadata payloads, and vector similarity search (`src/storage/qdrant_adapter.py`).
  - SQLite document metadata repository tracking ingestion lifecycle, statuses (`processing`, `indexed`, `failed`), character/chunk metrics, and error logs (`src/storage/sqlite_metadata.py`).
  - Unified indexing orchestrator with checksum-based idempotency handling (`src/indexing/service.py`).
  - Comprehensive unit and integration test suite (`tests/unit/test_embeddings.py`, `tests/unit/test_sqlite_metadata.py`, `tests/unit/test_qdrant_adapter.py`, `tests/integration/test_indexing.py`).
- **Validation Criteria**:
  - 51/51 Pytest tests passing cleanly (100% pass rate).
  - All 4 sample documents indexed into Qdrant and SQLite.
  - Idempotency verified: re-indexing identical documents skips duplicate vector insertion.
  - Direct vector similarity search verified with high semantic relevance on test queries.
- **Status**: Completed.

---

## Milestone 5: Hybrid Retrieval & Reranking Pipeline `[COMPLETED]`

- **Objective**: Combine dense semantic search and BM25 sparse search with Reciprocal Rank Fusion (RRF) and Cross-Encoder reranking.
- **Scope**:
  - BM25 lexical retriever with BM25Okapi, regex tokenization, and dynamic corpus synchronization (`src/retrieval/bm25.py`).
  - Dense retriever querying Qdrant with cosine similarity scoring (`src/retrieval/dense.py`).
  - Reciprocal Rank Fusion (RRF) combiner ($k=60$) unifying dense and sparse candidates (`src/retrieval/fusion.py`).
  - Hugging Face Cross-Encoder neural reranker integration (`cross-encoder/ms-marco-MiniLM-L-6-v2`) (`src/retrieval/reranker.py`).
  - Unified retrieval service supporting multiple modes (`HYBRID`, `DENSE_ONLY`, `BM25_ONLY`, `RRF_ONLY`) and latency profiling (`src/retrieval/service.py`).
  - Golden benchmark dataset (`tests/fixtures/eval_dataset.json`) and evaluation harness (`evaluation/eval_retrieval.py`).
  - Comprehensive unit and integration test suite (`tests/unit/test_bm25.py`, `tests/unit/test_dense_retrieval.py`, `tests/unit/test_fusion.py`, `tests/unit/test_reranker.py`, `tests/integration/test_retrieval.py`).
- **Validation Criteria**:
  - 69/69 Pytest tests passing cleanly (100% pass rate).
  - Quantitative benchmark demonstrates 100% Recall@1 and 1.0000 MRR across the golden benchmark query dataset.
  - Granular latency breakdowns verified across all retrieval stages.
- **Status**: Completed.

---

## Milestone 6: Context Engineering, Grounded Generation & Citations `[COMPLETED]`

- **Objective**: Synthesize grounded responses from retrieved context using a configurable LLM adapter, enforcing explicit citations, source verification, and fallback handling.
- **Scope**:
  - Context engineering engine managing deduplication, ranking preservation, character budgets, and structured block formatting (`src/generation/context.py`).
  - Grounded prompt templating isolating system rules, context, and user queries (`src/generation/prompts.py`).
  - Structured citation extraction and verification engine (`src/generation/citations.py`).
  - Provider-independent LLM adapter interface (`BaseLLMProvider`) with `OpenAIProvider` and `MockLLMProvider` (`src/generation/providers/`).
  - High-level grounded generation orchestrator with sufficiency checks and latency tracking (`src/generation/service.py`).
  - Comprehensive unit and integration test suite (`tests/unit/test_context_engineering.py`, `tests/unit/test_prompts.py`, `tests/unit/test_citations.py`, `tests/unit/test_llm_providers.py`, `tests/unit/test_insufficient_context.py`, `tests/integration/test_generation.py`).
- **Validation Criteria**:
  - 85/85 Pytest tests passing cleanly (100% pass rate).
  - Generated answers include verified citations matching source documents.
  - Unanswerable queries return explicit non-hallucinating fallback message.
- **Status**: Completed.

---

## Milestone 7: Application API + Streamlit RAG Assistant `[COMPLETED]`

- **Objective**: Expose the complete RAG pipeline through a robust FastAPI REST API and build an interactive Streamlit user interface for document management, question answering, citation exploration, and operational monitoring.
- **Scope**:
  - Pydantic schemas for API requests, responses, citations, source evidence, and status (`src/api/schemas.py`).
  - Document upload and lifecycle endpoints (`POST /api/v1/documents/upload`, `GET /api/v1/documents`, `GET /api/v1/documents/{id}`, `DELETE /api/v1/documents/{id}`) (`src/api/routes/documents.py`).
  - RAG query endpoint (`POST /api/v1/query`) (`src/api/routes/query.py`).
  - Operational health & knowledge base metrics endpoint (`GET /api/v1/status`) (`src/api/routes/status.py`).
  - Streamlit RAG Assistant web application with real-time health indicator, document uploader, conversational chat, verified citation badges, and expandable source evidence cards (`src/ui/app.py`).
  - Containerization configurations and networking validation (`docker-compose.yml`, `Dockerfile.api`, `Dockerfile.ui`).
  - Unit and end-to-end integration test suite (`tests/unit/test_api_documents.py`, `tests/unit/test_api_query.py`, `tests/unit/test_api_status.py`, `tests/integration/test_api_e2e.py`).
- **Validation Criteria**:
  - 94/94 Pytest tests passing cleanly (100% pass rate).
  - All REST endpoints validate inputs, handle exceptions gracefully, and return typed schemas.
  - Full end-to-end lifecycle verified (upload $\to$ index $\to$ query $\to$ citation $\to$ delete).
  - `docker compose config` passes syntax and networking verification.
- **Status**: Completed.

---

## Milestone 8: Quantitative Evaluation & Final Deployment Readiness `[NEXT]`

- **Objective**: Execute quantitative evaluation metrics and finalize production deployment packaging.
- **Scope**:
  - Standardized benchmark evaluation on golden dataset.
  - Multi-container Docker compose verification with Qdrant, FastAPI, and Streamlit.
- **Validation Criteria**:
  - All containers start, communicate across Docker network, and pass health checks.
- **Dependencies**: Milestone 7.
