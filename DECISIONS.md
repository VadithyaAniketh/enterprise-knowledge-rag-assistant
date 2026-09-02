# Architectural Decision Records (ADR)

This document tracks all foundational architectural decisions made for the **Enterprise Knowledge RAG Assistant**, along with their rationale, trade-offs, and status.

---

## ADR-001: Language & Runtime Platform Selection

- **Status**: Accepted
- **Context**: The system requires rich ecosystem support for document parsing, NLP/ML embeddings, vector databases, LLM orchestration, and rapid web prototyping.
- **Decision**: Standardize on **Python 3.13+** as the primary programming language across backend, processing pipelines, and frontend.
- **Consequences**:
  - *Positive*: First-class support for PyTorch/Hugging Face, FastAPI, Qdrant client, Streamlit, and scientific computing packages.
  - *Negative*: Requires careful dependency management and async optimization to maintain high concurrency.

---

## ADR-002: Modular Architecture without Multi-Agent Frameworks

- **Status**: Accepted
- **Context**: Multi-agent frameworks (e.g., CrewAI, AutoGen, LangGraph) often introduce excessive abstraction layers, non-deterministic loops, token overhead, and debugging complexity for standard document RAG pipelines.
- **Decision**: Build a clean, modular, deterministic pipeline separating document ingestion, indexing, hybrid retrieval, reranking, context assembly, and generation without multi-agent frameworks.
- **Consequences**:
  - *Positive*: Predictable latency, straightforward debugging, low token cost, simplified unit/integration testing.
  - *Negative*: Dynamic task delegation is out of scope (not required for standard organizational RAG).

---

## ADR-003: Vector Database Selection — Qdrant

- **Status**: Accepted
- **Context**: The system needs a robust, production-grade vector store capable of handling dense vector similarity search, rich payload/metadata filtering, and seamless local or containerized deployment.
- **Decision**: Select **Qdrant** as the primary vector database.
- **Consequences**:
  - *Positive*: Written in Rust (high performance and low memory footprint), native support for payload-based filtering, excellent Python SDK, easily containerized via Docker.
  - *Negative*: Requires running a Qdrant container or process alongside the application.

---

## ADR-004: Hybrid Retrieval Strategy (Dense + BM25 + Cross-Encoder Reranker)

- **Status**: Accepted
- **Context**: Pure vector search can struggle with exact keyword matches (part numbers, specific acronyms, names), while pure keyword search misses semantic synonyms. Furthermore, initial retrieval rankings often benefit from deep pairwise relevance re-scoring.
- **Decision**: Implement a two-stage hybrid retrieval architecture:
  1. Stage 1: Parallel dense vector search (Hugging Face embeddings) and sparse keyword search (BM25), merged via Reciprocal Rank Fusion (RRF).
  2. Stage 2: Hugging Face Cross-Encoder reranker applied to the top candidate chunks to determine final context rank.
- **Consequences**:
  - *Positive*: Maximizes retrieval precision and recall across both semantic and lexical query types.
  - *Negative*: Slightly higher query latency due to the cross-encoder inference step; requires careful top-\(K\) tuning.

---

## ADR-005: Decoupled & Configurable LLM Provider Interface

- **Status**: Accepted
- **Context**: Enterprise environments utilize varying LLM providers (e.g., OpenAI, Anthropic, Azure OpenAI, self-hosted Ollama/vLLM) and need flexibility without vendor lock-in.
- **Decision**: Abstract LLM interactions behind a unified provider adapter configurable entirely through environment variables.
- **Consequences**:
  - *Positive*: Seamless switching between commercial APIs and open-source models without changing core application code.
  - *Negative*: Advanced provider-specific features must be normalized across adapters.

---

## ADR-006: Lightweight Application Metadata Storage (SQLite)

- **Status**: Accepted
- **Context**: Tracking document ingestion statuses, upload manifests, and execution metadata requires relational storage. Introducing heavy relational databases (e.g., PostgreSQL) during early development adds unnecessary infrastructure overhead.
- **Decision**: Utilize **SQLite** as the default embedded relational database for application metadata.
- **Consequences**:
  - *Positive*: Zero external database infrastructure required for local and single-instance deployments; embedded and lightweight.
  - *Negative*: Concurrent high-volume write scalability is limited, but sufficient for the current scope.

---

## ADR-007: Separate Backend (FastAPI) and Frontend (Streamlit)

- **Status**: Accepted
- **Context**: The solution needs both a headless REST API for enterprise integration and a rich interactive user interface for human users.
- **Decision**: Implement **FastAPI** as the dedicated ASGI backend service and **Streamlit** as a separate frontend UI communicating strictly over HTTP REST endpoints.
- **Consequences**:
  - *Positive*: Decouples UI presentation from core business logic; allows external services to consume RAG APIs independently.
  - *Negative*: Requires managing two distinct services (coordinated via Docker Compose).

---

## ADR-008: Loop-Based, Test-Driven Incremental Development

- **Status**: Accepted
- **Context**: Complex AI systems risk regressions and architectural drift when features are added without rigorous verification.
- **Decision**: Strictly follow a loop-based development process: implement one milestone at a time, execute automated tests, verify results, update documentation, and await approval before advancing.
- **Consequences**:
  - *Positive*: High reliability, regression resistance, clean commit history, transparent progress tracking.
  - *Negative*: Requires disciplined pacing and testing before moving forward.

---

## ADR-009: Document Ingestion, Parsing & Structure-Aware Chunking

- **Status**: Accepted
- **Context**: Document ingestion must preserve critical document hierarchy (headings, sections, page numbers) without introducing heavy external frameworks that complicate debugging and dependency footprints.
- **Decision**: Implement lightweight, dedicated parsers (`pypdf` for PDF, `python-docx` for Word, native decoders with Latin-1 fallbacks for TXT/Markdown) coupled with a structure-aware recursive chunker that groups text by continuous section/page boundaries and computes deterministic SHA-256 chunk IDs.
- **Consequences**:
  - *Positive*: Pure Python, fast parsing, deterministic chunk IDs, metadata preservation (`page_number`, `section_title`) directly on `ChunkMetadata`, minimal external dependency footprint.
  - *Negative*: OCR for scanned non-text PDFs is deferred until a dedicated requirement is established.

---

## ADR-010: Vector Storage & Application Metadata Layer Design

- **Status**: Accepted
- **Context**: Vector points in Qdrant require standard UUID or integer IDs, while chunk text and metadata must be retrievable without re-parsing raw files. Document lifecycle states and duplicate prevention require fast relational lookups.
- **Decision**:
  1. Use **Qdrant** exclusively for dense vector embeddings and searchable chunk payloads (including full chunk text).
  2. Derive Qdrant point IDs deterministically via `UUIDv5(NAMESPACE_DNS, f"{document_id}::{chunk_id}")` ensuring idempotent upserts.
  3. Use **SQLite** with WAL mode for relational document tracking (checksums, statuses, total counts).
  4. Implement an idempotency check in `IndexingService`: skip indexing if SHA-256 checksum is unchanged unless `force_reindex=True`.
- **Consequences**:
  - *Positive*: Guarantees zero duplicate vectors on repeated ingestion runs, enables self-contained retrieval directly from Qdrant payloads, and isolates document lifecycle state in SQLite.
  - *Negative*: Dual storage requires careful transaction handling on document deletion.

---

## ADR-011: Hybrid Retrieval & Neural Cross-Encoder Reranking Architecture

- **Status**: Accepted
- **Context**: Relying exclusively on dense vector similarity or keyword search leads to blind spots on acronyms, part numbers, exact terms, or abstract semantic queries. Direct neural reranking over an entire document corpus is too slow for real-time queries.
- **Decision**: Implement a two-stage candidate retrieval and neural reranking architecture:
  1. **Candidate Retrieval ($K=20$)**: Run dense vector search on Qdrant in parallel with BM25Okapi sparse lexical search.
  2. **Rank Fusion**: Combine the candidate lists using Reciprocal Rank Fusion (RRF) with smoothing constant $k=60$.
  3. **Neural Reranking**: Apply `cross-encoder/ms-marco-MiniLM-L-6-v2` on the top fused candidates to reorder the final $K=5$ chunks by pairwise query-chunk relevance.
- **Consequences**:
  - *Positive*: Achieves state-of-the-art precision and recall across both lexical and semantic query types. Keeps Cross-Encoder compute bounded to only top-$K$ candidate pairs (~240ms on CPU).
  - *Negative*: Adds slight CPU latency for the Cross-Encoder step compared to pure BM25 or pure dense search.

---

## ADR-012: Context Engineering, Grounded Generation & Citation Verification Strategy

- **Status**: Accepted
- **Context**: Large Language Models risk hallucinating ungrounded facts or inventing invalid document citations when presented with unstructured context or unanswerable queries.
- **Decision**:
  1. **Traceable Context Structuring**: Format all retrieved evidence into explicit `[SOURCE N]` blocks preserving `Document`, `Page`, `Section`, and `Chunk ID`.
  2. **Prompt Isolation**: Strictly demarcate `SYSTEM INSTRUCTIONS`, `RETRIEVED CONTEXT`, and `USER QUESTION` to prevent prompt injection and instruction overriding.
  3. **Deterministic Inline Citations**: Require models to generate structured inline citation tags `[doc:document_name, page:X, section:Y]`.
  4. **Post-Generation Source Verification**: Automatically parse and verify all generated citations against the candidate source blocks provided in the prompt.
  5. **Relevance Thresholding & Fallback**: If retrieved chunks fall below the relevance threshold or context is absent, return an explicit fallback message stating lack of evidence without hallucination.
- **Consequences**:
  - *Positive*: Enforces strict factual grounding, provides verifiable traceability for enterprise compliance, and guarantees predictable behavior on out-of-scope questions.
  - *Negative*: Requires regex citation extraction and verification processing step (~0.1–0.2ms overhead).

---

## ADR-013: FastAPI REST Application & Streamlit UI Integration Architecture

- **Status**: Accepted
- **Context**: The application requires clean separation between server-side RAG orchestration and client-side web presentation, with clear API contracts and robust error propagation.
- **Decision**:
  1. Expose the entire pipeline via FastAPI endpoints (`/api/v1/documents/upload`, `/api/v1/documents`, `/api/v1/query`, `/api/v1/status`).
  2. Standardize request and response payloads using Pydantic models with rich OpenAPI docstrings.
  3. Implement Streamlit as a pure consumer communicating with FastAPI via standard HTTP REST requests.
  4. Coordinate multi-container orchestration via Docker Compose with dynamic `BACKEND_API_URL` environment variables.
- **Consequences**:
  - *Positive*: Decouples frontend and backend lifecycles; enables external enterprise systems to query the RAG API independently; provides an intuitive web interface.
  - *Negative*: Requires maintaining network coordination between services.
