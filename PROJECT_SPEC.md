# Project Specification: Enterprise Knowledge RAG Assistant

## 1. Project Objective

The **Enterprise Knowledge RAG Assistant** is a production-grade, modular Retrieval-Augmented Generation (RAG) system engineered to ingest, index, retrieve, and synthesize knowledge from diverse organizational documents. The system empowers enterprise users to interact with large document corpuses via natural language queries, delivering accurate, grounded answers accompanied by precise source citations, document comparison capabilities, and rigorous evaluation benchmarks.

---

## 2. Functional Requirements

### 2.1 Multi-Format Document Ingestion
- **Supported Formats**: Ingest and process documents in PDF (`.pdf`), Microsoft Word (`.docx`), Plain Text (`.txt`), and Markdown (`.md`).
- **Batch & Single Upload**: Support uploading individual files or batches of documents.
- **Validation**: Enforce file type validation, size limits, and corruption checks prior to ingestion.

### 2.2 Document Processing & Chunking
- **Text Extraction**: Cleanly extract structured text, headings, paragraphs, and list items from raw file formats.
- **Normalization & Cleaning**: Normalize whitespace, eliminate non-printable characters, remove artifacts, and standardize Unicode formatting.
- **Intelligent Chunking**: Implement semantic/hierarchical or recursive chunking with configurable chunk sizes and overlap to preserve contextual boundaries.
- **Metadata Preservation**: Preserve critical document metadata across all chunks, including:
  - `document_id`, `document_name`, `file_type`
  - `page_number` (where applicable)
  - `section_header` / hierarchy
  - `chunk_id`, `chunk_index`, `timestamp`

### 2.3 Knowledge Indexing & Storage
- **Embedding Generation**: Compute dense vector representations for each text chunk using Hugging Face embedding models.
- **Vector Database**: Store dense vectors, chunk text, and structured metadata payloads in a local/containerized **Qdrant** instance.
- **Application Metadata Store**: Persist document status, ingestion logs, and user metadata in a lightweight **SQLite** database.

### 2.4 Hybrid Retrieval & Reranking
- **Dense Vector Search**: Perform cosine or dot-product similarity search over dense embeddings in Qdrant.
- **BM25 Keyword Search**: Execute sparse keyword retrieval across the corpus using an inverted index to capture exact terms, acronyms, and part numbers.
- **Hybrid Fusion**: Combine dense and sparse retrieval ranks/scores (e.g., via Reciprocal Rank Fusion [RRF] or weighted score combination).
- **Cross-Encoder Reranking**: Apply a Hugging Face cross-encoder reranker over top candidate chunks to accurately re-score query-context relevance.

### 2.5 Context Engineering & Prompt Synthesis
- **Context Filtering**: Dynamically select top-ranked, deduplicated chunks within token budget limits.
- **Structured Context Assembly**: Format retrieved chunks with clear source attribution boundaries (Document Name, Page Number, Section Title, Chunk ID).
- **Prompt Safety & Guardrails**: System instructions enforcing strict factual grounding, explicit citation format, and fallback handling when evidence is insufficient.

### 2.6 Grounded Generation & Citation System
- **LLM Synthesis**: Generate concise, natural language responses utilizing an abstract, configurable LLM provider.
- **Explicit Citations**: Embed verifiable citations referencing source document names, pages, and chunk references directly in generated statements.
- **Evidence Snippets**: Expose supporting source passages alongside the answer for enterprise auditability.
- **Ungrounded / Insufficient Evidence Fallback**: Gracefully identify when retrieved context does not contain sufficient facts to answer the question, avoiding hallucinations.

### 2.7 Document Version Comparison
- **Diffing & Comparison**: Support comparing two versions of a document (e.g., Policy v1 vs. Policy v2).
- **Semantic Change Detection**: Extract additions, deletions, and structural changes across sections.
- **LLM Summary of Differences**: Generate executive summaries explaining key operational or legal changes between versions.

### 2.8 Application & APIs
- **Backend API**: High-performance RESTful API built on **FastAPI**.
  - Document upload & ingestion status endpoints
  - Query & streaming generation endpoints
  - Document comparison endpoints
  - Health checks & system diagnostic endpoints
- **User Interface**: Intuitive web UI built with **Streamlit**.
  - Document management & file upload dashboard
  - Conversational Q&A interface with inline citations and collapsible source evidence
  - Document comparison workspace

### 2.9 Evaluation & Quality Assurance
- **Retrieval Metrics**: Measure Hit Rate, Mean Reciprocal Rank (MRR), and Context Recall against a standardized evaluation dataset.
- **Generation Metrics**: Evaluate Faithfulness (groundedness) and Answer Relevance.
- **Latency & Performance**: Profile and report retrieval latency, reranking latency, and time-to-first-token.
- **Golden Evaluation Dataset**: Maintain a reproducible benchmark dataset of documents, questions, and ground-truth answers.

---

## 3. Non-Functional Requirements

- **Modularity**: Strict separation of concerns across ingestion, indexing, retrieval, reranking, generation, API, and UI layers.
- **Extensibility**: Pluggable components allowing swapping of embedding models, rerankers, vector databases, or LLM providers with minimal code alterations.
- **Reliability & Error Handling**: Comprehensive exception handling, retries for external service calls, and descriptive HTTP error responses.
- **Security & Privacy**: Zero hardcoded credentials or API keys; all sensitive configurations loaded strictly from environment variables.
- **Testability**: High test coverage via Pytest, supporting unit tests with mocks and integration tests against containerized dependencies.
- **Observability**: Structured logging (JSON or timestamped format), trace correlation, and clear operational logging.

---

## 4. Planned Technology Stack

| Category | Planned Technology |
| :--- | :--- |
| **Language & Runtime** | Python 3.13+ |
| **Backend Framework** | FastAPI (ASGI / Uvicorn) |
| **Frontend Framework** | Streamlit |
| **Vector Database** | Qdrant |
| **Sparse / Keyword Search** | BM25 (rank-bm25 or custom inverted index) |
| **Embedding Models** | Hugging Face Transformers / Sentence-Transformers |
| **Reranking Model** | Hugging Face Cross-Encoder |
| **LLM Provider** | Configurable provider interface (OpenAI / Anthropic / Local / etc. via env) |
| **Orchestration** | LangChain (utilized selectively where justified) |
| **Metadata Database** | SQLite (local/lightweight) |
| **Document Parsers** | pypdf / PyMuPDF, python-docx, markdown |
| **Testing** | Pytest, pytest-asyncio, pytest-cov |
| **Containerization** | Docker, Docker Compose |
| **Version Control** | Git |

---

## 5. Constraints & Architectural Boundaries

1. **No Unnecessary Infrastructure**: No deployment of Kafka, Kubernetes, Redis, or distributed message queues unless explicitly approved.
2. **No Multi-Agent Bloat**: No unneeded multi-agent frameworks (e.g., CrewAI, AutoGen); the system relies on clean, deterministic pipelines and state machines.
3. **No Hardcoded LLM Providers**: All LLM interactions must go through abstract adapters configured via environment variables.
4. **Local Execution First**: All core components must be verifiable and runnable in a local development environment.
5. **No Secret Commits**: No tokens, API keys, or private endpoints in repository commits.
