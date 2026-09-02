# System Architecture: Enterprise Knowledge RAG Assistant

> **Status Notice**: This document details the system architecture for the Enterprise Knowledge RAG Assistant.  
> - **[IMPLEMENTED]**: 
>   - Core Application Foundation (`src/core/`: Configuration, Structured Logging, Custom Exceptions, Health Endpoints, Container Definitions).
>   - Document Ingestion & Chunking Engine (`src/ingestion/`: Multi-Format Parsers for PDF, DOCX, TXT, MD; Non-destructive Text Normalization; Structure-Aware Chunking; Metadata Enrichment; Ingestion Pipeline).
>   - Knowledge Indexing & Storage Subsystem (`src/storage/`, `src/indexing/`: Hugging Face SentenceTransformer Embeddings; Qdrant Vector DB Client & Point Storage; SQLite Document/Chunk Metadata Store; Idempotent Indexing Service).
>   - Hybrid Retrieval & Neural Reranking Engine (`src/retrieval/`: Dense Qdrant Vector Search, BM25Okapi Lexical Search, Reciprocal Rank Fusion, Cross-Encoder Neural Reranking).
>   - Context Engineering & Grounded Generation Engine (`src/generation/`: Traceable Source Blocks, Character/Token Budgeting, Grounded Prompting, Structured Citations, Source Verification, Insufficient Context Fallback, LLM Provider Abstractions).
>   - Application API & Interactive Web Interface (`src/api/`, `src/ui/`: FastAPI REST Endpoints for Upload, Query, Document Management, and Operational Status; Streamlit RAG Assistant UI).
> - **[PLANNED]**: Automated Evaluation Benchmarking & Final Deployment Optimization.

---

## 1. High-Level Architectural Diagram

```mermaid
flowchart TD
    subgraph UI ["User Interface Layer [IMPLEMENTED]"]
        ST["Streamlit Web App\n(src/ui/app.py)"]
    end

    subgraph API ["API & Routing Layer [IMPLEMENTED]"]
        F岗["FastAPI REST Server\n(src/api/app.py)"]
        Endpoints["REST Endpoints:\nPOST /api/v1/documents/upload\nGET /api/v1/documents\nGET /api/v1/documents/{id}\nDELETE /api/v1/documents/{id}\nPOST /api/v1/query\nGET /api/v1/status\nGET /health"]
        F岗 --> Endpoints
    end

    subgraph Core ["Core Runtime Layer [IMPLEMENTED]"]
        Config["Pydantic Settings\n(src/core/config.py)"]
        Logs["Structured Logging\n(src/core/logging.py)"]
        Exceptions["Custom Exceptions\n(src/core/exceptions.py)"]
    end

    subgraph Ingestion ["Ingestion & Processing Engine [IMPLEMENTED]"]
        Detector["Document Detector\n(Magic Bytes & Extension Check)"]
        DocLoader["Multi-Format Parsers\n(PDF, DOCX, TXT, MD)"]
        Cleaner["Text Normalizer\n(Unicode NFKC, Whitespace, Artifacts)"]
        Chunker["Structure-Aware Chunker\n(Section & Page Boundary Preserving)"]
        Pipeline["Ingestion Pipeline\n(src/ingestion/pipeline.py)"]
        
        Detector --> DocLoader --> Cleaner --> Chunker --> Pipeline
    end

    subgraph Indexing ["Indexing & Storage Subsystem [IMPLEMENTED]"]
        IdxService["Indexing Service\n(src/indexing/service.py)"]
        Embedder["Hugging Face Embedding Service\n(src/storage/embeddings.py)"]
        QdrantAdapter["Qdrant Storage Adapter\n(src/storage/qdrant_adapter.py)"]
        QdrantDB[("Qdrant Vector Database\n(Dense Embeddings & Payload)")]
        SQLiteStore["SQLite Metadata Store\n(src/storage/sqlite_metadata.py)"]
        SQLiteDB[("SQLite Database\n(data/app_metadata.db)")]
        
        Pipeline --> IdxService
        IdxService --> Embedder
        IdxService --> QdrantAdapter --> QdrantDB
        IdxService --> SQLiteStore --> SQLiteDB
    end

    subgraph Retrieval ["Hybrid Retrieval & Reranking Engine [IMPLEMENTED]"]
        RetService["Retrieval Service\n(src/retrieval/service.py)"]
        DenseRetriever["Dense Semantic Retriever\n(src/retrieval/dense.py)"]
        SparseRetriever["BM25 Keyword Retriever\n(src/retrieval/bm25.py)"]
        Fusion["Reciprocal Rank Fusion\n(src/retrieval/fusion.py)"]
        Reranker["Cross-Encoder Reranker\n(src/retrieval/reranker.py)"]
        
        RetService --> DenseRetriever --> QdrantDB
        RetService --> SparseRetriever
        DenseRetriever --> Fusion
        SparseRetriever --> Fusion
        Fusion --> Reranker
    end

    subgraph Generation ["Context Engineering & Generation [IMPLEMENTED]"]
        GenService["Generation Service\n(src/generation/service.py)"]
        ContextBuilder["Context Engineer\n(src/generation/context.py)"]
        PromptEngine["Prompt Builder\n(src/generation/prompts.py)"]
        LLMAdapter["LLM Provider Adapters\n(OpenAI, Ollama, Mock)"]
        CitationEngine["Citation Verifier\n(src/generation/citations.py)"]
        
        RetService --> GenService
        GenService --> ContextBuilder --> PromptEngine --> LLMAdapter --> CitationEngine
    end

    ST <-->|"HTTP REST (JSON / Multipart)"| F岗
    F岗 -.-> Core
    Endpoints --> IdxService
    Endpoints --> GenService
    Endpoints --> SQLiteStore
    Endpoints --> QdrantAdapter
```

---

## 2. Major Components

### 2.1 Core Runtime & Configuration `[IMPLEMENTED]`
- **Settings Hierarchy**: Centralized `Settings` powered by `pydantic-settings` with sub-models (`AppSettings`, `QdrantSettings`, `SQLiteSettings`, `EmbeddingSettings`, `RerankerSettings`, `LLMSettings`, `IngestionSettings`). Environment variables override defaults automatically with zero hardcoded credentials.
- **Logging Subsystem**: Standardized logging with timestamp, log level, module, function name, and line number.
- **Exception Hierarchy**: Unified `AppError` base class mapping domain exceptions (`ConfigurationError`, `ValidationError`, `NotFoundError`, `IngestionError`, `StorageError`, `RetrievalError`, `GenerationError`) to appropriate HTTP status codes and structured JSON response bodies.

### 2.2 Ingestion & Processing Engine `[IMPLEMENTED]`
- **DocumentDetector (`src/ingestion/detector.py`)**: Validates file existence, size limits, supported extensions (`.pdf`, `.docx`, `.txt`, `.md`), and header signatures / magic bytes (`%PDF-`, zip/OpenXML containers) to reject invalid or corrupted payloads.
- **Multi-Format Parsers (`src/ingestion/parsers/`)**:
  - `PDFParser`: Leverages `pypdf.PdfReader` to extract text with 1-indexed page tracking (`page_number`), total page counts, and encryption detection.
  - `DOCXParser`: Uses `python-docx` to extract paragraphs, tables, and heading hierarchies (`Heading 1-6`, `Title`) with section mapping.
  - `TXTParser`: Reads raw text with UTF-8 / Latin-1 fallback and regex-based section detection.
  - `MarkdownParser`: Extracts Markdown blocks (`#`-headers, lists, code fences, blockquotes) while tracking heading levels.
- **TextNormalizer (`src/ingestion/normalizer.py`)**: Executes non-destructive normalization: NFKC Unicode standardization, non-breaking space replacement, CRLF to LF line conversion, unprintable control character removal, line-end whitespace stripping, and collapsing excessive blank lines to `\n\n`.
- **StructureAwareChunker (`src/ingestion/chunker.py`)**: Groups elements by continuous section and page boundaries, splits text recursively into atomic sentence/word units, applies configurable sliding-window overlap (`chunk_overlap`), generates deterministic SHA-256 chunk IDs, and attaches comprehensive `ChunkMetadata`.
- **IngestionPipeline (`src/ingestion/pipeline.py`)**: Unified orchestrator providing `process_file(...)` and `process_bytes(...)` returning typed `ProcessedDocument` instances.

### 2.3 Knowledge Indexing & Storage Subsystem `[IMPLEMENTED]`
- **EmbeddingService (`src/storage/embeddings.py`)**: Hugging Face SentenceTransformer wrapper (`sentence-transformers/all-MiniLM-L6-v2`) with lazy singleton caching, batch vectorization (`embed_chunks`), and dynamic dimension inspection (384-dimensional).
- **QdrantAdapter (`src/storage/qdrant_adapter.py`)**: Connects to local Docker or in-memory Qdrant. Automates collection creation with Cosine similarity distance, converts deterministic chunk IDs to UUIDv5 point IDs, writes rich payload metadata and chunk text, supports payload filtering, and executes vector similarity searches.
- **SQLiteMetadataStore (`src/storage/sqlite_metadata.py`)**: Embedded SQLite relational store with WAL mode managing `documents` and `document_chunks` tables. Tracks file size, SHA-256 checksums, chunk counts, character counts, ingestion timestamps, processing status (`processing`, `indexed`, `failed`), and error messages.
- **IndexingService (`src/indexing/service.py`)**: High-level indexing orchestrator uniting Ingestion, Embeddings, Qdrant, SQLite, and BM25 index synchronization with built-in idempotency.

### 2.4 Hybrid Retrieval & Neural Reranking Engine `[IMPLEMENTED]`
- **DenseRetriever (`src/retrieval/dense.py`)**: Generates dense query vector embeddings and searches Qdrant for nearest neighbor chunks with cosine similarity scoring.
- **BM25Retriever (`src/retrieval/bm25.py`)**: Lexical sparse search over chunk corpus using `BM25Okapi`, lowercased regex tokenization, metadata filtering, and automated corpus synchronization on document ingestion/deletion.
- **ReciprocalRankFusion (`src/retrieval/fusion.py`)**: Combines ranked dense and BM25 candidate lists:
  $$RRF(d) = \sum_{m \in \{\text{dense}, \text{bm25}\}} \frac{1}{k + r_m(d)}$$
  (default $k=60$), unifying disjoint and overlapping candidates while preserving multi-stage ranking metrics.
- **CrossEncoderReranker (`src/retrieval/reranker.py`)**: Performs neural pairwise cross-attention re-scoring on $(query, chunk\_text)$ pairs using `cross-encoder/ms-marco-MiniLM-L-6-v2`, returning final top-$K$ candidates ranked by true semantic relevance.
- **RetrievalService (`src/retrieval/service.py`)**: High-level orchestrator supporting multiple execution modes (`HYBRID`, `DENSE_ONLY`, `BM25_ONLY`, `RRF_ONLY`), metadata filtering, and detailed latency reporting.

### 2.5 Context Engineering & Grounded Generation Engine `[IMPLEMENTED]`
- **ContextEngineer (`src/generation/context.py`)**: Deduplicates chunks, preserves ranking order, formats structured source blocks (`[SOURCE N]`), enforces character/token budgets, and detects context insufficiency.
- **PromptBuilder (`src/generation/prompts.py`)**: Assembles structured chat messages strictly separating system instructions, context blocks, and user query with explicit citation formatting rules.
- **LLM Provider Adapters (`src/generation/providers/`)**: Provider-independent architecture (`BaseLLMProvider`) with implementations for OpenAI / OpenAI-compatible APIs (`OpenAIProvider`) and deterministic offline testing (`MockLLMProvider`).
- **CitationExtractor & Verifier (`src/generation/citations.py`)**: Regex-based extraction of structured citations (`[doc:..., page:..., section:...]`) and strict verification against retrieved context blocks to prevent hallucinated citations.
- **GenerationService (`src/generation/service.py`)**: High-level orchestrator returning typed `GenerationResponse` with answer text, verified citations, groundedness validation, and granular latency metrics.

### 2.6 Application Layer & User Interface `[IMPLEMENTED]`
- **FastAPI Core (`src/api/app.py`, `src/api/routes/`)**:
  - `POST /api/v1/documents/upload`: Validates format/size and indexes uploaded document.
  - `GET /api/v1/documents`: Lists all tracked documents and manifests.
  - `GET /api/v1/documents/{id}`: Returns single document details.
  - `DELETE /api/v1/documents/{id}`: Purges document and vectors across SQLite, Qdrant, and BM25.
  - `POST /api/v1/query`: Executes hybrid retrieval, context engineering, LLM generation, and citation verification.
  - `GET /api/v1/status`: Returns live operational health, Qdrant connectivity, and document/vector counts.
  - `GET /health` & `GET /api/v1/health`: System liveness and readiness probes.
- **Streamlit Web Application (`src/ui/app.py`)**:
  - Live system status metrics (API connectivity, Qdrant state, indexed document/vector count).
  - Document upload interface with real-time feedback on chunking and indexing.
  - Collapsible indexed documents manifest.
  - Chat interface preserving conversational history.
  - Verified citation badges and collapsible supporting source evidence cards.
  - Granular latency and active model breakdown.

---

## 3. End-to-End User Flow Sequence Diagram `[IMPLEMENTED]`

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Streamlit Web App
    participant API as FastAPI Backend
    participant Idx as IndexingService
    participant Gen as GenerationService

    User->>UI: Uploads "leave_policy.docx"
    UI->>API: POST /api/v1/documents/upload (Multipart)
    API->>Idx: index_bytes(content, "leave_policy.docx")
    Idx-->>API: DocumentIndexResult (chunks=4, vectors=4)
    API-->>UI: 201 Created (DocumentUploadResponse)
    UI-->>User: Displays Indexing Success & Updates Metrics

    User->>UI: Asks "What is the annual PTO accrual policy?"
    UI->>API: POST /api/v1/query (JSON: question, top_k=5)
    API->>Gen: generate(GenerationRequest)
    Gen-->>API: GenerationResponse (answer, citations, sources, latencies)
    API-->>UI: 200 OK (QueryApiResponse)
    UI-->>User: Renders Grounded Answer, Citation Badges & Evidence Cards
```
