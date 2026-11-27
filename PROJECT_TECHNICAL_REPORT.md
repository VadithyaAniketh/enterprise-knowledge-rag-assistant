# Enterprise Knowledge RAG Assistant — final technical report

**Prepared:** 28 November 2026, Asia/Calcutta

**Repository:** D:\EnterpriseKnowledgeRAG

**Inspected branch:** codex/local-free-tier-rag

**Inspected commit:** 89e807b — Complete local PDF OCR, polished RAG workspace and offline verification

**Scope:** the final local Windows application, including PDF OCR and the Atlas interface. This report is a new documentation file; it is not part of the inspected commit.

## How to read the evidence

This is a local document-search and answer-generation application, not a deployed enterprise service. “Enterprise” describes the intended document use case, not a verified security or availability certification.

The following labels distinguish evidence from interpretation:

- **Code-verified:** behavior follows from the inspected implementation at the commit above.
- **Execution-verified:** a retained test result or preceding recorded local acceptance check exercised that behavior.
- **Rationale:** an engineering explanation consistent with the implementation and constraints; it is not a measured comparison against every alternative.
- **Not established:** no adequate measurement, account inspection, or test result supports the claim.
- **Proposed:** a future improvement, not present functionality.

The working tree was clean at the start of this reporting task. No application code, environment file, database, model, or service configuration was changed to produce the report. Tests and live model calls were not repeated for this documentation task; the report distinguishes retained execution evidence from current read-only source inspection.

### Quick vocabulary

An **API** (application programming interface) exposes operations to another program; **HTTP** is the request/response protocol used between the UI and backend, and **HTTPS** adds transport encryption for the hosted request. A **chunk** is a passage cut from a document; a **corpus** is the collection of searchable passages. An **embedding** is a numeric representation of text, stored as a **vector**. A **prompt** is the instruction/context/question input sent to a model. A **hallucination** is a generated claim that is unsupported or incorrect. **OCR** recognizes text from an image. **BM25** is a keyword-scoring method; **RRF** means reciprocal-rank fusion; a **cross-encoder** jointly scores a question/passage pair. Their implementation details appear below. **CORS** (cross-origin resource sharing) is a browser-origin access policy, not user authentication. **ASGI** is the Python application/server interface used by FastAPI and Uvicorn.

### Evidence register

| ID | Evidence and scope |
|---|---|
| V1 | Git branch, clean initial status, commit history, and the complete 121-file tracked list at 89e807b. Section I inventories all 121 files. |
| V2 | Direct inspection of API, configuration, ingestion/OCR, indexing/recovery, storage, retrieval, generation, UI, scripts, test definitions/assertions, and configuration templates. Code takes precedence over historical prose. |
| V3 | Local data/cleanup-audit/offline-tests.txt: 153 passed, zero failures, one Starlette/httpx deprecation warning, 57.38 seconds, exit code 0. This is test-run duration, not application response latency. |
| V4 | Local data/cleanup-audit/live-workflow.json and REPORT.md: fresh safe-document browser upload into isolated storage; two chunks/two vectors; one Gemini request; both returned facts checked against opened evidence. |
| V5 | Local data/cleanup-audit/startup-verification.json: original document records preserved; two documents, twelve vectors, twelve BM25 chunks; normal API and UI health HTTP 200 after restart. These are historical check results, not a guarantee that services are running whenever the report is read. |
| V6 | Local data/stage2e-validation/resume-ui-checks.json and prior recorded acceptance work: actual user-document duplicate upload, cited factual answer and page-1 evidence; responsive/keyboard checks. Personal text and the filename are intentionally omitted here. |
| V7 | Local data/pdf-fix-validation/upload-counts.json and query-checks.json, synthetic PDF tests, and preceding direct PDF inspection: the failed one-page document had outlined glyphs rather than selectable text; OCR produced indexable content. No personal content is reproduced here. |
| V8 | Local data/cleanup-audit/cleanup-result.json and inventory-summary.json: cleanup/protection and historical environment-size measurements. Current model/OCR/package sizes below were also read directly on 28 November using file statistics, without modifying files. |
| V9 | Installed package metadata read on 28 November; the version table is a snapshot, not a lockfile or proof that a different fresh installation resolves identically. |

The evidence files under data/ are ignored local artifacts. A fresh clone will not contain these logs, screenshots, secrets, or databases. Historical claims in this report therefore identify their local evidence explicitly.

## Contents

- A. Project overview and scope
- B. Complete architecture and data movement
- C. Backend lifecycle, configuration and endpoints
- D. Document ingestion, OCR, indexing and persistence
- E. Retrieval, generation and the meaning of citations
- F. Technology choices and defensible alternatives
- G. Errors, security, privacy and operational boundaries
- H. Windows setup, demo, tests and measurements
- I. Complete tracked-file source guide
- J. Interview preparation and prioritized improvements
- K. Three review passes and verification limits

# A. Project overview

## A.1 Problem and intended users

Useful information is often buried across policy documents, handbooks, instructions and other files. Searching for a phrase alone may miss a differently worded passage; asking a general chatbot may produce an answer that does not reflect the organization's documents.

This project lets a user upload documents, search their passages, ask a question, and inspect the passages used to generate an answer. It is suitable for an interview demonstration, personal knowledge base or a small trusted local prototype. An employee or analyst looking up a policy is an intended user; a developer explaining ingestion, retrieval and model integration is another.

The completed local flow supports PDF, DOCX, TXT, MD and the .markdown extension. PDF pages without extractable text can use local optical character recognition (OCR): software recognizes letters from a rendered page image. OCR is implemented, not merely planned.

The interface is branded **Atlas**. That is a presentation name suggesting a guide through knowledge; it is not a different backend, model, agent framework or algorithm.

## A.2 What retrieval-augmented generation means here

A large language model (LLM) produces text from an input prompt. This application first **retrieves** relevant document passages, then adds those passages to the prompt before asking the LLM to answer. This is retrieval-augmented generation (RAG).

The documents do not retrain Gemini. Indexing turns document passages into searchable representations; question-time retrieval selects some of those passages. Gemini receives the selected material and the question, rather than having permanent model memory of the uploaded library.

For example, the safe demo document says that the fictional Moonbeam travel cap is INR 1,250 per day and receipts are due within seven calendar days after return. Retrieval should find that passage, generation should express those facts, and the UI should expose its evidence. A general answer about typical travel policies would not be sufficient.

RAG makes updates and source inspection possible without training a model. It cannot guarantee correct extraction, complete retrieval, faithful generation or semantic truth. An incorrect document can still yield a well-cited incorrect answer.

## A.3 Implemented versus unsupported

| Implemented in this version | Important boundary |
|---|---|
| Multi-format upload and indexing, checksums and duplicate handling | One selected file per UI upload action; no ingestion job queue or streaming progress API. |
| Local text parsing, page-preserving PDF extraction and local Tesseract fallback | OCR is conditional, English is the installed language, and complex layout recognition is limited. |
| Local CPU embedding and cross-encoder models | These two ML models are downloaded locally; “no Ollama” does not mean “no local models.” |
| Persistent embedded Qdrant plus SQLite metadata | One API process owns the embedded directory. This is not a distributed deployment. |
| Dense and keyword retrieval, fusion and reranking | Normal question API uses hybrid retrieval; alternate modes and metadata filters are internal capabilities, not UI controls. |
| Gemini through a configurable compatible HTTP provider | Internet, a valid key and usable project quota are required for hosted answers. |
| Structured citation extraction, reference verification, evidence panels | Reference verification does not fact-check every assertion. |
| Restart reconstruction of BM25 | Incomplete/inconsistent indexed data can prevent API startup; metadata alone is not recovered text. |
| REST deletion across storage layers | No delete button in the final UI. Use the API only for documents intentionally selected for deletion. |
| Polished Streamlit workspace, drafts, upload receipts, source controls, error states | Chat history is Streamlit session state, not persistent conversation storage or conversational retrieval memory. |
| Tests, an isolated offline runner and a small retrieval evaluation harness | No final statistically meaningful benchmark, load test, production security assessment or service-level objective is established. |

Not implemented: document version comparison, authentication, authorization, per-user collections, tenant isolation, document-level access controls, conversational follow-up resolution, web crawling, connectors, scheduled ingestion, distributed workers, semantic claim verification, automatic quota management, or a fully offline answer-generating LLM. The comparison/evaluation/utility package stubs do not supply these missing features.

# B. Complete architecture and data movement

## B.1 Component diagram

~~~mermaid
flowchart LR
    subgraph PC["Windows computer"]
        Browser["Browser"]
        UI["Streamlit / Atlas :8501"]
        API["FastAPI / Uvicorn :8000"]
        Parse["Detector → parser → normalizer → chunker"]
        OCR["PyMuPDF render → local Tesseract"]
        Embed["SentenceTransformer CPU"]
        Q["Embedded Qdrant<br/>vectors + chunk text + metadata"]
        S["SQLite<br/>manifests + lifecycle state"]
        BM["BM25 corpus in API memory"]
        RET["Dense + BM25 → RRF → cross-encoder"]
        GEN["Context → prompt → provider adapter"]
        VER["Citation extraction + reference verification"]
        CACHE["Model cache on D:"]
        Browser <--> UI
        UI <-->|"localhost HTTP / JSON / multipart"| API
        API --> Parse
        Parse -->|"page has no text"| OCR
        OCR --> Parse
        Parse --> Embed
        Embed --> Q
        Parse --> S
        Parse --> BM
        API --> RET
        RET <--> Q
        RET <--> BM
        RET --> GEN
        CACHE --> Embed
        CACHE --> RET
        GEN --> VER
        VER --> API
        Q -->|"startup restore, checked against SQLite"| BM
        S -.->|"manifest verification"| BM
    end
    Gemini["External Google Gemini API<br/>hosted proprietary model"]
    GEN <-->|"HTTPS: question + selected excerpts + source labels"| Gemini
~~~

The diagram summarizes actual classes; it does not imply a separate operating-system process for every box. Parsing, embeddings, Qdrant client, SQLite operations, BM25, retrieval, prompts and provider code live inside the API process. Tesseract runs as a local subprocess when needed. Streamlit is a separate Python server; the browser renders its UI.

## B.2 Upload flow and boundaries

1. The browser submits a file to Streamlit.
2. APIClient.upload sends multipart file bytes to FastAPI over localhost.
3. The API validates extension, non-empty bytes and configured size, then IndexingService handles the document.
4. DocumentDetector validates the byte signature and IngestionPipeline chooses a parser.
5. The parser normalizes extracted text and emits structural elements. PDF extraction may invoke local OCR.
6. StructureAwareChunker creates source-attributed passages.
7. EmbeddingService encodes chunks using the local model.
8. IndexingService coordinates a processing manifest in SQLite, Qdrant replacement/upsert, indexed status, and BM25 update.
9. The synchronous HTTP response reports actual counts, duration and duplicate status. The UI stores a receipt in session state.

The application does not archive original uploaded binaries as a document repository. Framework upload handling may spool temporary files; the indexing code primarily works with bytes and stores derived content/metadata. Keep originals independently for re-ingestion and disaster recovery.

## B.3 Question flow and boundaries

1. Streamlit sends the current question, selected top_k and context budget.
2. GenerationService constructs an internal hybrid RetrievalRequest.
3. Dense retrieval encodes the question locally and searches Qdrant. BM25 scores keyword matches in its in-memory corpus.
4. Reciprocal-rank fusion combines ranks, then a local cross-encoder reranks candidate passages.
5. ContextEngineer deduplicates chunk IDs and selects source blocks under a character-budget policy.
6. PromptBuilder creates system instructions and a user message containing context and question.
7. OpenAIProvider uses HTTPX to call Google's compatible chat-completions endpoint. Despite the class name, no OpenAI model or OpenAI SDK is used for Gemini.
8. CitationExtractor and CitationVerifier map references back to the supplied source blocks.
9. FastAPI returns answer, citations, source passages, flags, model/provider names and latency breakdown.
10. Streamlit renders the answer and lets the user open a cited passage.

A question is independent of earlier questions. Previous chat messages are displayed locally in the Streamlit session but are not added to the model request.

## B.4 Why API and UI are separate

The API owns business logic and persistent storage; the UI owns presentation, transient drafts and conversation display. This supports direct API tests, Swagger inspection, another future frontend, and a shared backend implementation without importing Streamlit into retrieval/storage code.

The trade-off is two running processes, HTTP calls, timeouts and startup coordination. A single Streamlit app could directly call service classes and remove that boundary, but would couple presentation reruns to storage/model lifetime. React or another SPA could give finer client-side control, but would add a build/runtime/tooling setup that this local demo did not require.

## B.5 Final frontend behavior

Atlas uses a dark mineral-ink sidebar, light cool-paper content area and amethyst accents. Native theme values include #161925, #F8F9FC and #6550CF. System typography and Streamlit Material icons avoid a new remote image/custom-font dependency. Local CSS supplies 150ms button transitions, 220ms entrance effects, responsive rules and visible keyboard focus; prefers-reduced-motion disables those effects. The recorded visual review covered 1105px desktop, 820px laptop and 390px narrow widths. This is observed review plus implemented styling, not a full accessibility certification or automated visual-regression suite.

**Document library** contains the file chooser, explicit indexing action, actual pending-request state, persistent upload receipt, filename search and document lifecycle/count display. It does not show invented percentage progress. Row labels derive from stored metadata/status; the connection/status warning and recovery checks are separate from those display labels.

**Ask workspace** offers editable starter drafts, a chat composer, clearly separated answer states, citation buttons and expandable passages. A starter does not make a hosted request until submission. A citation button selects the corresponding retrieved source and opens its panel; it does not open the original PDF file at a visual page viewer. Responses are displayed after the non-streaming request finishes; CSS appearance is not token streaming.

The UI caches status/document reads for five seconds with at most eight cache entries. Refresh connection and successful indexing clear that cache; this is not continuous background status polling. Chat history, source selection and the last upload receipt use Streamlit session state. New conversation clears chat/source selection without deleting indexed documents. The input disables repeated submission during its active request, but that is a UI guard rather than server-side global quota control.

# C. Backend, configuration and endpoints

## C.1 Application creation and lifecycle

Code: src/api/app.py, src/api/dependencies.py, src/indexing/recovery.py.

**Application factory:** create_app constructs FastAPI, adds CORS middleware, installs exception handlers and includes health, documents, query and status routers. A module-level app is what Uvicorn imports.

**Startup:** the async lifespan function loads cached settings, configures logging, resolves Qdrant/SQLite/BM25 dependencies, then calls restore_bm25 before yielding control to normal request serving. Dependency overrides are honored for those startup factories, which supports isolated tests.

**Shutdown:** finally closes the adapter, releasing the embedded Qdrant directory lock, then clears API service caches. SQLite opens/closes connections per operation; there is no long-lived SQLite connection to close here.

**Dependency injection:** FastAPI Depends asks factory functions for shared services. lru_cache on no-argument factories effectively makes one service instance per process. Indexing, retrieval and status resolve the same adapter and BM25 instance. Retrieval's dense retriever shares the embedding service.

The embedding and cross-encoder models load lazily, on the first actual encoding/reranking request. Their own cached factories are separate from clear_service_caches; not every model singleton is explicitly cleared by that function. A full process restart naturally creates new model objects, while an in-process lifespan restart can reuse those separate model caches.

**Important configuration nuance:** create_app(settings=...) controls application metadata/debug behavior, but lifespan and dependency factories use get_settings. Passing a Settings object to create_app is not a complete per-app override of all global service configuration. Tests use environment changes, cache clearing and dependency overrides to isolate services.

## C.2 Configuration loading and paths

Pydantic Settings reads the checkout's .env using an absolute path derived from src/core/config.py, with environment-variable overrides. Unknown fields are ignored; most sub-settings support population by field name and aliases. get_settings caches the aggregate, so restart after configuration changes.

| Setting or group | Actual use |
|---|---|
| QDRANT_MODE | local by default; explicit memory and server modes remain supported. |
| QDRANT_PATH | Persistent embedded directory; relative values resolve against the checkout, not the shell's current folder. |
| LOCAL_METADATA_PATH | SQLite path chosen by default in local and memory modes. |
| SQLITE_DB_PATH / SQLITE_DATABASE_PATH | Legacy/server-mode aliases for db_path; explicit injected SQLiteSettings in tests can select another file. |
| MODEL_CACHE_PATH | Shared configurable directory for local embedding and reranker snapshots. |
| EMBEDDING_MODEL / EMBEDDING_MODEL_NAME | Model name, CPU device by default; actual dimension is obtained from the loaded model. |
| RERANKER_MODEL / RERANKER_MODEL_NAME | Cross-encoder name and device. |
| LLM_PROVIDER / LLM_MODEL / LLM_API_BASE / LLM_API_KEY | Hosted provider selection, model, endpoint and private credential. |
| LLM_TIMEOUT_SECONDS | Timeout passed to the hosted HTTP client; default 60 seconds. |
| CHUNK_SIZE / CHUNK_OVERLAP | Defaults 512 and 64 **characters**, not tokens. |
| MAX_UPLOAD_SIZE_MB | Route-level size check; default 25 × 1024 × 1024 bytes. Other fixed limits also exist; see G. |
| PDF_OCR_* / TESSERACT_CMD | OCR enablement, DPI, language, per-page subprocess timeout and executable override. |
| APP_* / LOG_LEVEL | App metadata/debug and logging. Uvicorn host/port are selected by launch arguments, not automatically by APP_HOST/APP_PORT. |
| BACKEND_API_URL | The UI reads this directly from its process environment. It does not load the backend .env to obtain it. |

data_directory selects RAG_DATA_DIR when set. Otherwise Windows uses D:\EnterpriseKnowledgeRAGData if D: exists, or LOCALAPPDATA\EnterpriseKnowledgeRAG; non-Windows defaults to a directory under the user's home. These defaults do not depend on D:\EnterpriseKnowledgeRAG being the checkout name. The example .env deliberately supplies Windows-specific absolute external paths; another machine must adjust the template.

**Defaults versus final configuration:** raw LLMSettings defaults are still openai / gpt-4o-mini. The final template/configured project selects gemini / gemini-3.5-flash-lite. Do not claim that a checkout without an appropriate .env automatically selects Gemini.

**Unused configuration expectations:** LLM_TEMPERATURE and LLM_MAX_TOKENS exist as settings, but the normal question route builds GenerationRequest without copying them. Its defaults, 0.0 and 1024, are passed to the provider. Changing only those .env fields is not demonstrated to change API query generation. Direct GenerationRequest callers can set them. The backend API also does not expose system-prompt overrides, retrieval mode or metadata filters in QueryApiRequest.

## C.3 Endpoint contract

Interactive documentation is /docs; the OpenAPI schema is /openapi.json. FastAPI also supplies /redoc unless disabled; this project does not disable it. These generated routes are not extra business-service endpoints.

| Method and route | Input | Output and principal path | Typical errors |
|---|---|---|---|
| GET /health | None | 200: status, app, version, environment, UTC timestamp. health_check uses settings. | Startup failure means no ready service; this route does not test the model/provider or storage contents. |
| GET /api/v1/health | None | Same liveness-style response through v1_health_check. | Same limitations as /health. |
| POST /api/v1/documents/upload | Multipart field file; supported extension and non-empty bytes | 201 DocumentUploadResponse: ID/name/type, chunk/vector counts, status, duplicate flag, duration. IndexingService.index_bytes → ingestion → storage. A duplicate also returns 201, with skipped_duplicate. | 422 validation/unreadable PDF; embedding/storage/indexing failures can produce 500 or propagated storage errors. |
| GET /api/v1/documents | None; no pagination/query filters | 200 list of DocumentItemResponse rows from SQLiteMetadataStore.list_documents. Includes lifecycle states, counts, checksums, timestamps and optional error information. | Database error normally StorageError/502. A listed metadata row is not proof that content is retrievable. |
| GET /api/v1/documents/{document_id} | Document ID path | 200 one metadata manifest, same schema; SQLiteMetadataStore.get_document. | 404 if absent; database error. |
| DELETE /api/v1/documents/{document_id} | Document ID path | 200 deleted-status object after IndexingService.delete_document coordinates all stores. | 404 absent; 500 HTTPException if complete deletion failed; partial failure can leave retryable state. |
| POST /api/v1/query | JSON QueryApiRequest | 200 QueryApiResponse: question, answer, citations, sources, is_grounded, has_sufficient_context, model/provider, latency. GenerationService.generate performs the full question flow. | 422 malformed/empty question; storage/model failures; provider 429, 502, 503 or 504. |
| GET /api/v1/status | None | 200 KnowledgeBaseStatusResponse with mode/path, counts, BM25 count, configured model names and healthy/degraded state. | Storage exceptions may prevent a response. It is not a hosted-model health probe. |

QueryApiRequest accepts question length 1–2000, top_k default 5 within 1–20, max_context_chars default 4000 within 500–16000, and optional relevance_threshold. Whitespace-only input is also rejected by the route. The UI starts at top_k 3 and offers 1–10; this differs intentionally from the API default. It sends a 4000-character budget and null threshold.

Upload responses report numbers returned by the completed request, not an upload job ID. The frontend does not poll a background indexing job because no such API exists.

## C.4 Coordination, health and concurrency

A process-wide threading.RLock wraps indexing, deletion, retrieval and status calculations through synchronized. It serializes these operations within one process, allowing reentrant nested calls. The query's prompt/model generation stage runs after retrieval has released that lock; its citations refer to the retrieved snapshot, not necessarily to storage after a simultaneous later deletion.

SQLite transactions protect individual SQL operations, but no shared transaction spans SQLite, Qdrant and BM25. Cleanup is compensating logic rather than distributed atomicity.

Status considers storage connected, all document records in indexed state, and equal indexed chunk/vector/BM25 counts. This catches many incomplete states but equal counts alone cannot prove identical content. Startup recovery performs the stronger identity/text/vector checks.

Only one API worker should use the embedded Qdrant directory. Two API processes are not coordinated by the Python lock, and embedded Qdrant uses exclusive directory ownership. Do not add --reload or multiple workers against that directory for the interview run.

The upload route is async but calls synchronous parsing/OCR/embedding/indexing directly. That can block the event loop during a request. Query is a synchronous route handled through FastAPI's normal threadpool; retrieval is still serialized. “Async FastAPI” therefore does not mean every expensive stage executes concurrently or in the background.

# D. Document ingestion and persistent storage

## D.1 Validation and parser selection

DocumentDetector checks file existence/type for local paths, or receives explicit bytes and filename for uploads. It rejects zero bytes, oversize input and unsupported extensions. It computes the SHA-256 content digest: a deterministic fingerprint of the bytes.

Validation is lightweight, not a full malware or format-security scanner:

- PDF must start with %PDF.
- DOCX must start with ZIP magic bytes and be readable as ZIP. Its structural check accepts at least one of the expected content-types/document entry names; python-docx performs the subsequent actual open.
- TXT/Markdown use UTF-8, with Latin-1 fallback. Latin-1 decodes arbitrary byte values, so successful decoding alone does not prove that a file is meaningful text.

The route, detector and parser work together; an extension check alone is not the whole validation story.

## D.2 Parsing by format

| Format | Implementation | Extracted structure and limits |
|---|---|---|
| PDF | PDFParser, pypdf then PyMuPDF, optional local OCR | Per-page text, heuristic headings/paragraphs and page numbers. This is not a complete visual layout/table understanding engine. |
| DOCX | DOCXParser using python-docx | Paragraph text, heading styles/levels and flattened table rows joined by vertical bars. Tables are processed after paragraphs, so exact original paragraph/table interleaving is not preserved. No authoritative Word pagination is produced. |
| TXT | TXTParser | Paragraphs split on blank lines and heuristic first-line headings. The heading regex is case-insensitive and can overclassify short ordinary lines. |
| MD/.markdown | MarkdownParser | Blank-line blocks, hash headings, simple lists and fenced-code heuristics. This is not a complete CommonMark AST parser; complicated nesting and blank lines in code blocks can lose structure. |

BaseParser defines the common parse(content, metadata) interface. Each parser returns an ExtractedDocument, consisting of metadata, an ordered element list and full normalized text.

## D.3 The real PDF failure and final fix

**Historically verified root cause:** the one-page user-supplied PDF that failed indexing displayed letters as **vector outlines**. Those are drawing paths shaped like letters, rather than actual PDF text objects. Direct page inspection found no fonts/text operators and no embedded raster images; pypdf and the alternate text extractor both returned no text. The loss occurred during extraction, before chunking or embedding. Calling it a scanned image or merely “bad font encoding” would be inaccurate.

The original indexer eventually raised “Document contains no indexable text,” surfaced as HTTP 500. Switching text-extraction libraries alone could not recover letters that were stored only as shapes.

**Final, code-verified page algorithm:**

1. Open a PyMuPDF document and attempt a pypdf reader. Reject encrypted/password-protected documents with an unlocked-copy instruction.
2. For each page, try pypdf.extract_text and normalize its result.
3. If that result has no alphanumeric characters, try PyMuPDF get_text("text", sort=True).
4. If it still has no alphanumeric characters, inspect whether the page has images or vector drawings.
5. A page with images/drawings goes to local OCR. A page without such visible-content indicators is marked blank and skipped.
6. Preserve its 1-based page number and structural extraction metadata: page, method and character count.
7. If the entire PDF is unreadable/blank, raise UnreadableDocumentError with HTTP 422. An unreadable visible page can fail the whole PDF instead of silently dropping that page.

**OCR operation:** find_tesseract checks an explicit TESSERACT_CMD, PATH, the application data directory's tools/tesseract/tesseract.exe, then the standard Windows Program Files installation. The first two native extractors still handle selectable-text PDFs without OCR.

PyMuPDF renders a page to PNG at the configured DPI (default 300). Tesseract receives PNG via stdin and returns recognized text through stdout, using language eng and page segmentation mode 3. A sibling tessdata directory is supplied when present. No remote OCR endpoint or pytesseract wrapper is used. Raster bytes and OCR output pass through memory/pipes rather than an application-created OCR image file.

The helper rejects renders estimated above 25,000,000 pixels and applies a default 60-second timeout to the OCR subprocess. That timeout does not separately bound the preceding PyMuPDF rendering call. OCR error output is suppressed because it can include document details. Missing engine, failed language data, timeout or no recognized alphanumeric text yields an actionable 422.

**Execution evidence:** actual-document indexing produced ten chunks and ten vectors; a factual answer was matched to retrieved page-1 evidence in earlier acceptance checks. No private filename, document text or personal answer is included here. The regression suite uses synthetic outlined paths and synthetic raster text, not the personal PDF.

**Remaining limits:** a page with even a little extractable alphanumeric text does not trigger OCR for unreadable material elsewhere on that same page. Garbled but alphanumeric extraction can also bypass fallback. Diagrams or decorative drawings without text can trigger OCR and then a 422. OCR accuracy, reading order and multilingual performance are not guaranteed.

## D.4 Normalization and chunking

TextNormalizer uses Unicode NFKC normalization, removes selected controls/zero-width characters, standardizes line endings, trims lines, reduces horizontal whitespace and collapses excessive blank lines. Casing and ordinary punctuation remain. NFKC is not lossless at the byte/glyph level: compatibility characters can change. “Preserves meaning” is an intention, not a guarantee for every specialized document.

StructureAwareChunker groups elements at page and section/heading boundaries, then splits text into sentence-like units and smaller word groups. It targets 512 characters with up to 64 characters of trailing whole-unit overlap. Overlap is not exactly 64 characters and does not continue across different grouped context boundaries.

Page/section metadata follows each chunk. This is why a retrieved passage can identify a PDF page. DOCX/TXT/Markdown sections are inferred, and PDF headings are heuristic; attribution quality depends on extraction.

**Code limits worth defending honestly:**

- chunk_size is a target, not a proven universal hard bound. A single overlong word is not split into characters, and adding retained overlap to the next large unit can exceed the target.
- min_chunk_size is accepted by the chunker constructor but is not actually used to merge or suppress short tail chunks.
- Tests demonstrate the bounds on supplied fixtures, not every adversarial string.
- Character limits do not exactly match model token limits; an embedding model can truncate inputs according to its own tokenizer configuration.

## D.5 IDs, metadata and duplicates

| Object | Actual identity rule |
|---|---|
| File digest | SHA-256 of original file bytes. |
| Default document ID | doc_ plus the first 16 hex characters of SHA-256(filename + "::" + checksum). |
| Chunk ID | First 24 hex characters of SHA-256(document ID, chunk index and stripped chunk text, with the implementation's separators). |
| Qdrant point ID | Deterministic UUIDv5 of document ID + "::" + chunk ID under the DNS namespace. |

Metadata includes original filename/type, optional source path, checksums, sizes, timestamps, page/section, chunk index and character/word counts. For uploaded bytes, source_path need not identify an archived original because there is no original-file archive.

IndexingService first looks for the checksum in SQLite. It skips only when the record is indexed, expected chunk IDs are non-empty and agree with complete Qdrant payload chunks, text exists, and persisted vectors are usable. It refreshes that document's BM25 corpus entries even on a duplicate.

Identical bytes uploaded under another filename can be deduplicated to the existing record and retain its original name/ID; checksum-based lookup occurs before generating a new filename-dependent document identity. Different versions of a document have different checksums and normally become separate documents, not a version-comparison workflow.

Chunking settings and model version are not part of the duplicate fingerprint. A changed chunking/model configuration does not automatically invalidate an identical-file duplicate. The service has force_reindex for Python callers; there is no force-reindex flag in the public upload schema or UI.

## D.6 Embeddings and vectors

An embedding is a list of numbers that places text in a space where related passages tend to be closer. It is a searchable representation, not a stored answer or a guarantee of semantic equivalence.

EmbeddingService loads sentence-transformers/all-MiniLM-L6-v2 locally on CPU, encodes chunks and queries, and requests normalized embeddings. The final model produces 384 numbers per embedding. The service obtains the real dimension from the loaded model rather than blindly trusting the configured 384. Batch encoding defaults to 32 items. Empty individual input returns a zero vector after determining dimension; normal ingestion rejects documents with no chunks.

Qdrant collections are created using cosine distance and the dimension of supplied embeddings. Cosine similarity measures vector direction; it is not a probability that a passage answers a question.

Changing the model is not just changing a label: existing vectors must be regenerated into a matching store. Even another 384-dimensional model can have incompatible semantics. The project does not store a validated model/revision fingerprint beside each collection or automatically migrate embeddings.

## D.7 Why Qdrant, SQLite and BM25 each exist

| Component | Persistent? | Stored information | Why it exists here |
|---|---|---|---|
| Embedded Qdrant | Yes, local path | Dense vectors; full normalized chunk text; document/chunk metadata payload | Semantic similarity search and the authoritative text corpus for rebuilding keyword retrieval. |
| SQLite | Yes, local file | documents and document_chunks tables, lifecycle state, digest, counts, IDs, page/section and timestamps | Document listing, duplicate lookup, state transitions, chunk manifests and cross-store consistency checks. It does **not** store chunk text in this schema. |
| BM25Retriever | Index/corpus in process RAM | Chunk text/metadata map, tokenized corpus and BM25Okapi scoring structure | Exact-term keyword retrieval. It is rebuilt from persistent text; there is no separate serialized BM25 index file. |

SQLite enables write-ahead logging (WAL) and foreign keys; deleting a document cascades its chunk rows. Each operation opens a connection with a 15-second database timeout, uses parameterized SQL and closes the connection.

Qdrant supports explicitly selected local, memory, injected-client and server modes. **There is no silent fallback to memory** when local/server setup fails. Server-only payload indexes are not claimed to accelerate embedded-local mode. Do not describe the local client as a separately running Qdrant server or assume a distributed/HNSW performance profile was benchmarked.

## D.8 Commit sequence, failure cleanup and restart

**Successful indexing sequence:** parse/chunk → compute embeddings before replacement → SQLite processing manifest → remove stale Qdrant points → Qdrant upsert with wait=True → SQLite indexed status → remove old BM25 entries and add new chunks.

If embedding fails before replacement, a prior indexed version is preserved. Once replacement starts, exceptions trigger removal of BM25 entries, attempted Qdrant cleanup and failed-state recording. Failed rows are not presented as successfully indexed. A parsing failure happens before that write sequence; it need not create a failed SQLite row.

This is not atomic across stores. A crash or a failure in compensation itself can leave inconsistent state or mask the initiating error. Forced replacement does not retain an automatic rollback copy of old vectors. Keep matching backups and original documents.

**Deletion sequence:** remember prior metadata → mark deleting → delete Qdrant points → remove BM25 document → delete SQLite row/cascading chunk rows. If vector deletion fails before it completes, the prior state is restored where possible. Later failure can leave a deleting record for retry; the service returns false and the route reports failure. It does not silently claim all stores are clean.

**Restart reconstruction:** restore_bm25 loads indexed SQLite manifests, derives expected document/chunk pairs, and reads all Qdrant chunks using paginated scrolls of 256 points. persisted_chunks also retrieves vectors and rejects missing, incorrectly sized or non-finite vectors. Recovery requires the exact pair set, expected count, and non-empty text. It then clears and rebuilds BM25.

If stores disagree, startup fails visibly rather than claiming partial recovery. A matching empty pair can start with an empty corpus. Non-indexed lifecycle rows can still make operational status degraded.

**Legacy limitation:** six legacy document records in old SQLite data are not six recovered searchable documents. Metadata does not contain the original chunk text or reconstruct missing vectors. Without matching old Qdrant payloads/vectors or original documents, semantic and lexical content cannot be recovered from those manifests. Preserve the legacy files unchanged; do not repoint active storage to them as a “migration.” Any recovery/re-upload should use deliberately chosen matching paths and be validated separately.

# E. Retrieval and answer generation

## E.1 Dense retrieval

**Plain explanation:** find passages with similar meaning even when they use different words.

**Implementation:** DenseRetriever embeds the query with the same local model and calls QdrantAdapter.search_vectors. The adapter builds equality metadata filters when supplied and uses query_points with payloads included. Hits become typed ScoredChunk objects containing scores and attribution.

A query about “expenses while traveling” can be related to “travel reimbursement.” This example illustrates the purpose; it is not a measured synonym benchmark. A semantically nearby result can still fail to answer the actual question.

## E.2 BM25 keyword retrieval

**Plain explanation:** prefer passages containing useful query words, while considering word frequency and passage length.

**Implementation:** BM25Retriever tokenizes lowercase word sequences with the regex \b\w+\b and uses rank_bm25.BM25Okapi. It computes scores over the in-memory corpus, discards non-positive matches, applies optional equality metadata filters and returns ranked chunks.

BM25's ordinary intuition is term frequency, inverse document frequency (rarer terms are more informative), and length normalization. The library defaults are used; this project does not independently tune its k1/b parameters.

For tiny corpora, this implementation floors BM25 IDF values to at least 1e-6 so exact matching terms remain eligible for fusion. That is a project-specific adjustment, covered by small-corpus regression tests. It does not turn keyword scores into calibrated confidence.

A specific code or term such as “receipts” can be useful even when a dense similarity model prefers a more general travel passage. Tokenization is not a special identifier parser: punctuation-heavy tokens such as C++ lose punctuation.

## E.3 Reciprocal-rank fusion

**Plain explanation:** combine where a passage appears in each search list, rather than adding incompatible raw similarity and keyword scores.

**Implementation:** ReciprocalRankFusion.fuse merges by chunk ID and adds:

~~~text
RRF(chunk) = sum over result lists containing the chunk:
             1 / (60 + rank_in_that_list)
~~~

Ranks are 1-based. A chunk at dense rank 1 and BM25 rank 2 receives 1/61 + 1/62, about 0.03252. A chunk present only at rank 1 receives about 0.01639. These are arithmetic examples, not confidence percentages.

GenerationService asks each retriever for candidate_k = max(20, top_k × 4). Fusion keeps at most candidate_k combined candidates before reranking; it does not rerank the entire unbounded union. The normal UI top_k 3 therefore uses up to 20 fused candidates.

The code comment calls candidate retrieval “Parallel,” but the dense call and BM25 call execute **sequentially**. There is no parallel task executor in that method.

## E.4 Cross-encoder reranking

**Plain explanation:** after a cheap search narrows the choices, read the question and each candidate passage together to choose the most relevant passages.

**Implementation:** CrossEncoderReranker lazily loads cross-encoder/ms-marco-MiniLM-L-6-v2 on CPU. It predicts scores for (query, passage) pairs, attaches reranker_score, replaces final score with that value, sorts and keeps top_k. Unlike independent embeddings, a cross-encoder jointly processes the pair; it is too costly to apply indiscriminately to a large corpus, hence candidate retrieval first.

This can distinguish a reimbursement cap from a passage mentioning travel but discussing equipment returns. The model's scores are not a universal probability or a demonstrated no-answer threshold.

The sort uses a truthiness fallback for a zero score, so an exact 0.0 can be treated as the fallback low value. This edge case has not been established as harmless by a dedicated regression. It is a code-review limitation, not a reported failed interview demo.

Internal modes dense_only, bm25_only and rrf_only support tests and evaluation. The public generation route selects hybrid and reranking by default; no UI switch exposes those alternatives.

## E.5 Context construction and prompts

ContextEngineer walks reranked chunks, removes repeated chunk IDs, and constructs [SOURCE N] blocks with document name, page, section, chunk ID and content. It does not deduplicate semantically overlapping passages or redact personal information.

The default normal API/UI context budget is 4000 characters. Lower-ranked blocks that would exceed the budget are omitted once a block has already been selected. The **first** block is allowed even if it alone exceeds the budget; consequently this is not an absolute token/context ceiling. “Truncated chunks” in statistics means omitted blocks, not necessarily clipped text. The token estimate is approximately chunk character count divided by four; it omits some prompt/header overhead and is not Gemini token accounting.

Optional relevance_threshold checks whether the best returned score reaches a threshold; it is not a per-assertion support check, and does not individually remove every lower-scoring block. The UI sends null, so it disables this numerical rejection gate. No calibrated threshold for this corpus has been established.

PromptBuilder sends two messages:

1. System: answer only from retrieved documentation, preserve facts/numbers, cite derived claims and return the specified insufficient-information sentence when the material does not answer.
2. User: delimited retrieved context plus the current question.

No fine-tuning, tool-using agent, LangChain graph or conversation-history prompt is involved.

Prompt injection means instructions in an uploaded passage or question try to override the intended answering rules. Delimiting context and putting rules in a system message are useful structure, but this implementation has no demonstrated adversarial prompt-injection defense or document-trust policy.

## E.6 Hosted request and provider architecture

BaseLLMProvider defines generate, check_health and model/provider properties. get_llm_provider returns a deterministic MockLLMProvider for mock; several other provider labels select the common OpenAIProvider adapter.

For final Gemini configuration the adapter uses:

~~~text
POST https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
Authorization: Bearer <credential held only in backend memory>
JSON: model, messages, temperature, max_tokens
~~~

The actual project model is gemini-3.5-flash-lite. It responded in recorded local checks. This is not a claim of permanent availability or a published limit applying to this account.

The adapter uses HTTPX, not the OpenAI Python package. It makes one request and has no automatic retry/backoff, provider failover, answer streaming or billing-management feature. Google's official documentation describes the compatible base URL and REST interface. [Official compatibility reference](https://aistudio.google.com/docs/openai).

**Gemini is proprietary, hosted by Google; it is not an open-weight local model.** The two local retrieval models have downloadable weights, but that does not make the hosted answer model open-weight. Groq is a configurable compatible hosted alternative; a suitable open-weight model's access, license, availability and account quota would need separate verification. No Groq live acceptance result is claimed. Provider labels such as azure/ollama/localai/vllm are adapter routes, not proof that every provider's special API semantics have been fully integrated or tested.

## E.7 Four different meanings of “source” and “verified”

| Term | What it means in this code | What it does not establish |
|---|---|---|
| Retrieved source | A ContextBlock selected from retrieved chunks and sent to the model | That it contains the answer or is factually correct. |
| Citation | A recognized reference string generated by the LLM | That the named file/page exists in this context. |
| Structurally verified citation | The reference maps to a supplied block, matching filename and any parsed page/section/chunk constraints | That the associated sentence follows from that passage. |
| Fact supported by source | A reader or a separate semantic-checking method determines that the actual assertion is supported | This is not automatically proven by the citation flag. |

CitationExtractor recognizes document/page/section tags and [SOURCE N] tags. CitationVerifier compares document names case-insensitively with whitespace trimming; page and normalized section must match when specified. A source-index reference retains its exact chunk identity. A document-only reference can match the first compatible block for that document rather than uniquely identify which passage supported each claim.

Malformed or unrecognized reference syntax can be ignored. An unresolvable source-index tag is not necessarily emitted as an invalid Citation object. A non-integer parsed page can become unspecified rather than a failed strict page constraint. These are reasons that “all parsed references passed” is weaker than “every claim has a valid, precise citation.”

GenerationService sets is_grounded when there are no unverified parsed citations and either at least one verified citation exists or the answer is the recognized refusal. An uncited substantive answer is no longer marked grounded merely because the parsed citation list is empty. Nevertheless one valid reference somewhere in a longer answer does not prove every sentence is covered.

The UI deliberately labels the positive state **Source references verified**, not “all facts certified.” Citation buttons open matched chunks, and the user should compare actual numbers/claims with that passage.

## E.8 Insufficient information

If no context blocks are available, or the optional numerical threshold rejects the context, the service returns its deterministic insufficient-information sentence without calling generate. It reports has_sufficient_context=false, zero generation latency and no citations. That refusal can have is_grounded=true: the flag does not mean there is affirmative supporting evidence.

With non-empty retrieved context, the prompt asks Gemini to refuse if it cannot answer. The code recognizes the exact configured refusal sentence as a substring, case-insensitively. A differently worded model refusal might not set has_sufficient_context=false.

Dense retrieval generally supplies some nearby passages for a non-empty collection, even for an unsupported question. Because the UI disables thresholding, many no-answer decisions depend on model compliance with the prompt. A past unsupported demo question received an honest refusal, but no exhaustive hallucination or adversarial-prompt guarantee follows from one success.

# F. Technology choices and realistic alternatives

These are project-specific reasons, not rankings of technologies in general. The source and tests establish that the selected stack works for the demonstrated workload; they do not establish that it is faster or more accurate than all alternatives.

| Technology | Role and reason it fits this project | Realistic alternative and trade-off |
|---|---|---|
| Python | One language connects parsing, local ML, storage, HTTP and UI. This reduces integration work for a local demonstration. Python 3.13.7 is the tested environment. | TypeScript/Node provides a natural custom-web stack; local model execution and Python document libraries would require different libraries or a separate service. There is no measured language-performance comparison. |
| FastAPI | Typed request/response models, routers, dependency injection and generated API documentation expose the RAG service independently of the UI. | Flask is simpler for a small REST service but needs equivalent validation/documentation wiring. Django offers broader auth/admin features with more framework surface than this prototype uses. |
| Uvicorn | Serves the ASGI application, the Python protocol FastAPI uses for HTTP/lifecycle integration. One worker matches embedded-store ownership. | Hypercorn is another ASGI server. More workers are not an automatic upgrade while storage is process-owned. |
| Streamlit 1.62 | Atlas reuses Python, native accessible controls, session state and AppTest. Local CSS/theme files supply the visual system without a Node build or decorative packages. | React/Vite can support finer client interactions and richer streaming, but adds a frontend build, JavaScript dependencies and another development workflow. A single HTML/HTMX frontend is another middle ground; it would still require rewriting and testing interaction/state behavior. |
| Embedded Qdrant | Persistent vector/payload storage without Docker or a separate database service. Its client API also supports explicit server mode for a future storage transition. Actual restart tests passed. | FAISS gives a local vector index but needs separate persistence, payload mapping and deletion coordination. Chroma is another local vector store. pgvector centralizes SQL/vector storage but requires a PostgreSQL installation/service. None was benchmarked here. |
| SQLite | Zero-service relational manifests, transactions and lifecycle state. WAL/foreign keys and explicit closure fit a single-PC API. | PostgreSQL fits shared multi-process services better but adds deployment/admin work. Putting all metadata only in Qdrant could remove cross-store consistency problems but would require redesigning manifest/status queries and transactional expectations. |
| Sentence Transformers | Loads the two local models and handles tokenization, pooling, batch inference and cross-encoder prediction. | Raw Transformers plus manual pooling removes one abstraction but requires more model-specific code; ONNX/OpenVINO may improve a measured CPU workload at the cost of conversion/runtime compatibility work. No such optimized runtime is used in the final app. |
| all-MiniLM-L6-v2 | 384-dimensional local normalized vectors; its actual cache subtree is about 91.6 million bytes. CPU operation and provided semantic retrieval tests passed. | Larger E5/BGE-family embedding models or hosted embeddings may improve some datasets but require evaluation, different storage dimensions/model migration, and possibly more RAM, disk or service cost. The chosen model is a pragmatic demonstrated baseline, not a proven optimum. |
| BM25Okapi / rank-bm25 | Small local keyword engine; complements semantic search on exact vocabulary without a search server. | SQLite FTS5 could reduce a separate in-memory corpus; Lucene/OpenSearch brings richer search features with deployment cost. BM25's full rebuild/whole-corpus scoring becomes a limitation as data grows. |
| Reciprocal-rank fusion | Combines two ranked lists without requiring score distributions to be comparable; implementation is short and directly tested. | Weighted normalized-score addition needs calibration. A learned fusion model needs training/evaluation data. RRF's rank-only approach can lose useful score magnitude and requires candidate-size tuning. |
| ms-marco-MiniLM-L6-v2 cross-encoder | Joint query/passage scoring of a small candidate pool; local CPU, existing model cache and reranking tests support its use. | Skip reranking to reduce CPU work, use a larger reranker for potentially stronger ranking, or call a hosted reranking API. Those options change latency, disk, privacy or cost and require an ablation evaluation. |
| Gemini hosted model | Supplies answer generation while avoiding a locally hosted generative-model runtime/large weights. It worked through the existing compatible provider and the user's configured account. | A suitable open-weight model hosted by Groq may fit an open-weight requirement, but free availability/limits and model suitability need verification. Local generation offers stronger network independence but adds generative-model storage/compute and contradicts the selected hosted-generation approach. |
| HTTPX | Both UI-to-API and API-to-Gemini calls use explicit timeouts; MockTransport permits deterministic provider/error tests. | The OpenAI SDK offers a compatible client abstraction but was unnecessary for the small REST payload. requests is declared in requirements but is not the normal provider/UI HTTP implementation. |
| Pydantic + pydantic-settings | Validate schemas and load checkout-anchored settings with aliases. api_key is excluded from LLMSettings repr. | Dataclasses plus manual environment parsing reduce dependencies but require bespoke validation/errors. They would not automatically supply FastAPI's request schema support. |
| pypdf + PyMuPDF | Keep the existing native PDF workflow, add a second extraction implementation and reliable local page rendering for OCR. | pdfplumber can offer layout-oriented extraction but does not by itself turn outlined glyphs into PDF text. A cloud document API adds external disclosure/cost and was deliberately avoided. |
| Tesseract | Local OCR solves the demonstrated outline-only page failure without sending full PDFs to a service. Existing portable installation works on this PC. | Windows OCR APIs, EasyOCR or PaddleOCR are possible; they add platform integration constraints or ML runtimes/models. Always-OCR would add cost and potential recognition errors to already-searchable pages, so fallback is conditional. |
| python-docx and simple text/Markdown parsers | Word structure plus lightweight text processing cover the supported document formats without a broad document-conversion service. | Unstructured/Docling-style pipelines or full Markdown AST parsing offer broader layout/format handling with more dependencies and behavior to evaluate. They are not implemented. |
| PyTorch, Transformers, tokenizers, NumPy and Hugging Face Hub | Transitive ML tooling supplies local inference and model snapshot downloads. prepare_models restricts selected files to avoid downloading alternative framework weights unnecessarily. | Alternative inference engines require model conversion and compatibility checks. NumPy and huggingface_hub are imported directly by project code/scripts but supplied transitively by the declared ML stack; declaring every direct import explicitly is a possible packaging improvement. |
| pytest, pytest-asyncio, FastAPI TestClient and Streamlit AppTest | Test deterministic algorithms, real cached models, temporary databases, API contracts, provider failures and UI state without consuming hosted quota. | unittest needs more custom fixture setup; a dedicated browser test framework can automate richer viewport/DOM checks but adds tooling. Recorded browser acceptance complements AppTest; AppTest is not a full visual-regression suite. |
| Standard-library hashlib, UUID, sqlite3, pathlib and threading | Deterministic identities, local paths, embedded SQL and process-local synchronization need no extra server/framework. | Managed storage/queues/identity services offer stronger operational features but would materially change the lightweight local architecture. |

Both retrieval model cards identify downloadable Apache-2.0 models; that statement concerns those models, not Gemini. Their published descriptions explain the 384-dimensional encoder and cross-encoder ranking purpose. They do not prove this application's business-domain accuracy. [Embedding model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), [reranker model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2).

The project deliberately uses direct service composition rather than an agent framework. The API calls known stages in a fixed order. That makes the flow explainable but does not by itself solve orchestration at scale.

# G. Error handling, security and privacy

## G.1 How errors travel

Domain errors inherit AppError and normally become:

~~~json
{
  "error": {
    "type": "UnreadableDocumentError",
    "message": "Actionable explanation",
    "details": {}
  }
}
~~~

FastAPI's own validation errors and HTTPException use its standard detail payload instead. APIClient reads the custom error.message shape; an unrecognized error payload becomes a generic retry message rather than exposing arbitrary HTML.

A status code describes the HTTP outcome. Here 422 means the supplied input cannot be processed as required, 404 means a requested record is absent, 429 means a provider rate/quota limit, 502 means an upstream/dependency or provider-response problem, 503 means provider transport unavailability, 504 means provider timeout, and 500 means an internal/unclassified processing failure. Mapping a provider 401 to API 502 is deliberate: it is the backend's provider credential/access problem, not an API end-user login challenge.

| Situation | Actual backend path/status | What the user sees and important gap |
|---|---|---|
| Unsupported extension, empty bytes, invalid signature, oversize file | ValidationError 422; malformed request may use FastAPI's own 422 | Upload failure with domain explanation when in the custom shape. A framework error may become a generic UI message. |
| Blank, damaged, encrypted or unsupported PDF | UnreadableDocumentError 422 from PDFParser | Searchable/unlocked/clearer-document guidance rather than the old generic 500. |
| OCR missing, disabled, too-large render, timeout, language/process failure or no recognized text | Local OCR helper → 422 | Specific page and practical local OCR/export guidance. Raw OCR stderr is not exposed. |
| Some non-PDF parser failures | IngestionError defaults to 500 | DOCX open failures are not uniformly reclassified as client-readable 422 errors; that remains a gap. |
| Embedding/model-cache failure | StorageError 502 inside the model service; indexer often wraps indexing-stage exceptions as AppError 500 | Actual model-load/index failure, not a fake successful result. There is no automatic dense/reranker fallback on missing models. |
| Qdrant path locked/unopenable | StorageError during startup | API may fail to become available; UI shows API disconnected. It does not switch to volatile memory. |
| SQLite/Qdrant/BM25 mismatch | Recovery raises before startup completes; runtime status can be degraded | Restore matching storage or deliberately re-upload originals. Do not delete user data as a first troubleshooting step. |
| Partial indexing/storage failure | Attempted compensation and failed state; usually 500 from indexer | Failure with possible retained failed metadata. Compensation itself can fail, so “always rolled back” is not accurate. |
| Missing record on get/delete | 404 | API error; UI has no deletion control. |
| Incomplete deletion | HTTPException 500 after service returns false | Swagger/API shows detail. APIClient's generic handling of this shape is a gap if deletion is added to the UI later. |
| Missing LLM key | GenerationError 502, before generation network call | Set LLM_API_KEY locally; do not paste it into chat. Empty-context refusal does not require generate to use a key. |
| Gemini 401/403 | Adapter maps to GenerationError 502 | Authentication/permission guidance without forwarding provider body or key. |
| Model 404 | Adapter maps to 502 | Check LLM_MODEL/access/availability. |
| Provider 429 | GenerationError 429; numeric Retry-After up to 86400 seconds can be retained in details | Quota/rate-limit message. UI shows message/status but no countdown, automatic retry or surfaced quota dashboard. |
| Provider timeout | HTTPX timeout → GenerationError 504 | Retry later or adjust provider timeout; UI displays query failure. |
| Provider DNS/network/proxy failure | HTTPX RequestError → GenerationError 503 | Internet/DNS/proxy/firewall guidance. |
| Empty choices, empty answer, invalid provider JSON | GenerationError 502 | Useful generic provider-response message; raw body suppressed. |
| UI cannot reach local API | APIClient catches HTTPX error | Start Terminal 1 and use Refresh connection. |
| UI-side timeout | Upload client 240s; query client 150s; metadata reads 5s | Timeout notice suggests checking document status before retrying. A client timeout does not prove the backend stopped processing. |

The provider suppresses raw response bodies, exception text and request URLs in its errors, and logs only failed provider status. Tests deliberately inject a fake secret into failures and verify it does not appear in exposed messages/logs/settings repr. This is a tested defense for that adapter, not a universal guarantee that every subsystem/log is redacted.

## G.2 Scope of key protection

The LLM key belongs in the checkout's ignored .env, under LLM_API_KEY, entered only locally. LLMSettings excludes it from representation. The UI never sends that key to the browser or uses it in its own localhost API requests. The backend adds it to an HTTPS Authorization header when calling the provider. Gemini's base URL is restricted to the official compatible endpoint by the adapter.

.gitignore excludes .env, most environment variants, local data, virtual environments, database files, model/cache artifacts and backup/validation locations under data. It explicitly permits the required src/storage Python source package; the earlier broad storage ignore problem is corrected.

Ignoring a file is not encryption or access control. .env and backups can contain secrets readable by the local Windows account. Qdrant text payloads and SQLite metadata are not application-encrypted. Repository ignore rules do not remove an already-tracked secret; handle any actual disclosure by revoking/rotating the key outside the application.

## G.3 Localhost and enterprise-security limitations

The demonstrated Uvicorn and Streamlit commands bind to 127.0.0.1. They do not intentionally expose the servers to the LAN. However, localhost binding is a deployment precaution, not identity-based authorization.

There is no API authentication, authorization or tenant separation. CORS permits all origins/methods/headers with credentials enabled; it is not a strict allowlist. Do not expose this unchanged application publicly or treat arbitrary websites/local users as trusted. The code's “production-oriented” description does not establish production readiness.

The template/debug defaults enable APP_DEBUG. The generic exception handler may include exception details when debug is enabled, and framework debug behavior can reveal internal details. For an interview or any broader demonstration, APP_DEBUG=false is a sensible local configuration choice; this report does not modify the existing .env.

No malware scanner, PDF sandbox, decompressed DOCX size limit, total PDF page-count limit, end-to-end OCR job timeout or request-level resource budget is implemented. The file-size check happens after reading uploaded content, and OCR rendering can be substantial. The fixed local UI/detector 25 MiB limits can also conflict with increasing only MAX_UPLOAD_SIZE_MB.

HTML escaping protects the custom source/filename fragments; it is not a general content-security policy. Generated answers still go through the normal Markdown renderer, without an application-level allowlist for links or image URLs. A shared deployment would need a deliberate untrusted-content policy in addition to HTML escaping.

## G.4 Personal-document privacy and external services

Parsing, OCR, embeddings, vector storage, lexical retrieval and reranking execute locally in the selected configuration. There is no external OCR call and no uploaded-PDF attachment in the Gemini request.

Question answering **does transmit the current question and selected passage text plus filenames/page/section/chunk labels to Google**. A short document may fit almost entirely in selected context. “Only excerpts” does not guarantee that personal information is absent or that very short documents are only partially disclosed. There is no automatic PII redaction or user access filter.

The UI explicitly warns about relevant passages being sent to the hosted model. Server-side Streamlit session state contains displayed messages/evidence; it is not a durable chat database and should not be described as browser-only storage. The browser naturally receives the rendered answer and evidence.

Logs include uploaded filenames, IDs/counts and truncated questions. They do not normally log full retrieved text or generated answer bodies, but question/filename logging can itself be sensitive. Bad citation tags and some database/storage exceptions may be logged. Avoid confidential demonstrations and public diagnostic dumps.

Provider retention/data-use terms and account controls were not audited. Do not assert zero retention, training exclusion, enterprise contractual protection or local-only answer generation.

## G.5 Free-tier and provider boundaries

The requested setup avoids Docker, Ollama, paid-credit purchases and enabling billing. The application has no code that provisions billing, purchases quota or verifies a project's billing status.

The configured model responded in recorded live checks. Those responses establish practical access at those times; they do not independently establish that the project is unbilled or has a particular RPM/TPM/RPD allowance. Free/unbilled operation was the user's constraint; account-specific tier and numerical allowance were not independently inspected in the retained evidence.

Free-tier access is quota-limited and can change with model/project policy. Verify the owning project's actual model allowance in Google AI Studio, not by assuming a public table applies. The official rate-limit documentation directs users to active project limits. [Official rate-limit documentation](https://aistudio.google.com/docs/rate-limits), [project limits](https://aistudio.google.com/rate-limit).

Gemini success does not make the adapter an enforcement mechanism against a paid account. If a key is tied to billing-enabled resources, application code does not impose a verified spending cap. The quota error's user-facing wording is guidance, not billing-state evidence.

# H. Running, demonstrating and verifying

## H.1 Prerequisites and tested environment

The tested local environment uses Windows, Python 3.13.7 and the existing .venv. pyproject declares Python >=3.11; a cross-version or cross-platform compatibility matrix was not executed. No Docker, Ollama, GPU or standalone Qdrant service is needed for this local path.

Required for complete operation:

1. Repository source and compatible Python packages.
2. The two cached local retrieval models.
3. Writable, matching Qdrant/SQLite paths and one API process per embedded directory.
4. A local Tesseract executable and language data for pages that require OCR. Searchable PDFs and other formats do not require the OCR executable.
5. Internet access, a locally entered Gemini key, available model access and account quota for hosted answers.
6. A browser; VS Code is a convenient editor/terminal host, not an application runtime dependency.

Installed-version snapshot read from package metadata on 28 November:

| Package | Observed version |
|---|---|
| fastapi / uvicorn | 0.141.1 / 0.52.4 |
| streamlit | 1.62.0 |
| pydantic / pydantic-settings | 2.13.5 / 2.15.0 |
| httpx / python-multipart | 0.28.1 / 0.0.32 |
| sentence-transformers / torch | 6.0.1 / 2.13.0 |
| transformers / huggingface-hub / numpy | 5.16.1 / 1.29.0 / 2.5.2 |
| qdrant-client / rank-bm25 | 1.19.0 / 0.2.2 |
| pypdf / PyMuPDF / python-docx | 6.16.2 / 1.28.2 / 1.2.0 |
| pytest / pytest-asyncio / pytest-cov | 9.1.1 / 1.4.0 / 7.1.0 |

These values are observations, not recommendations that every reader upgrade to those versions. Requirements use ranges, and model downloads follow main rather than immutable revision pins. A bit-for-bit reproducible rebuild is therefore **not** guaranteed. The existing environment and backups are valuable evidence of a known working setup.

## H.2 Existing PC: exact Windows PowerShell launch commands

Open D:\EnterpriseKnowledgeRAG as the VS Code folder. Use **PowerShell**, with two terminals. Do not recreate .venv or overwrite .env on this working computer. The executable is invoked explicitly, so virtual-environment activation and PowerShell activation-script policy changes are unnecessary.

**Terminal 1 — API:**

~~~powershell
Set-Location -LiteralPath 'D:\EnterpriseKnowledgeRAG'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe -B -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --workers 1
~~~

Wait for “Application startup complete” before using the UI. Offline flags prevent intentional Hugging Face downloads during the demo; they do not disable the separate HTTPS call to Gemini.

**Terminal 2 — frontend:**

~~~powershell
Set-Location -LiteralPath 'D:\EnterpriseKnowledgeRAG'
$env:BACKEND_API_URL = 'http://127.0.0.1:8000'
.\.venv\Scripts\python.exe -B -m streamlit run src/ui/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
~~~

Run from the repository root so Streamlit loads .streamlit/config.toml. Backend data paths remain anchored even from another working directory, but that does not mean Streamlit discovers the same theme file from any directory.

| URL | Purpose |
|---|---|
| http://127.0.0.1:8501 | Atlas UI |
| http://127.0.0.1:8000/docs | Interactive API documentation |
| http://127.0.0.1:8000/openapi.json | Generated machine-readable API contract |
| http://127.0.0.1:8000/health | Basic liveness |
| http://127.0.0.1:8000/api/v1/status | Storage mode/counts and configured model labels |

Stop each owned terminal process with **Ctrl+C in that terminal**. Do not start duplicate copies on the same port/path. The prior cleanup run relaunched the API, started a fresh temporary UI for acceptance, and checked the original UI's HTTP health. It did not automate VS Code's integrated terminal itself. The commands are verified PowerShell launch forms; the editor-specific manual interaction remains the user's responsibility.

### Command Prompt distinction

PowerShell's $env: syntax is not valid in cmd.exe. If deliberately using Command Prompt instead:

~~~bat
cd /d D:\EnterpriseKnowledgeRAG
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
.venv\Scripts\python.exe -B -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --workers 1
~~~

In a second Command Prompt:

~~~bat
cd /d D:\EnterpriseKnowledgeRAG
set BACKEND_API_URL=http://127.0.0.1:8000
.venv\Scripts\python.exe -B -m streamlit run src/ui/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
~~~

These cmd.exe equivalents are shell translations, not separately executed acceptance evidence.

## H.3 Fresh installation instructions, separate from the preserved environment

The following is for a **new checkout/environment only**. It was not executed during this reporting task, and no package-resolution/clean-machine rebuild is claimed.

~~~powershell
Set-Location -LiteralPath 'D:\EnterpriseKnowledgeRAG'
if (Test-Path -LiteralPath '.venv') {
    throw 'An environment already exists. Preserve it and use the existing-PC commands.'
}
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
~~~

The editable installation makes the src package importable for helper scripts; the dev extra installs test dependencies. requirements-dev.txt, which includes requirements.txt, is an alternative dependency-list route. Do not install both as an alleged additional application requirement. CPU-wheel availability depends on Python/platform; consult the official Windows/Pip/CPU selector if the install command has no matching distribution. [PyTorch installation reference](https://pytorch.org/get-started/locally/).

Edit .env locally with the final provider/storage/model values from .env.example. Create a key only in [Google AI Studio](https://aistudio.google.com/apikey), keep the owning project unbilled if that is the intended constraint, and enter it in **LLM_API_KEY** locally. Do not echo the key or copy it into the report/chat.

For initial model preparation, ensure download-blocking flags are absent in that setup terminal:

~~~powershell
Remove-Item Env:HF_HUB_OFFLINE -ErrorAction SilentlyContinue
Remove-Item Env:TRANSFORMERS_OFFLINE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -B scripts\prepare_models.py
~~~

This helper downloads only selected files for the configured encoder and reranker, preferring safetensors when present, and prints revision/cache-size metadata. It does not download an answer-generating model. Do this setup before enabling demo offline flags. A moving main revision is a reproducibility limitation.

OCR needs a native executable in addition to pip-installed PyMuPDF. Follow [Tesseract's Windows installation guidance](https://github.com/tesseract-ocr/tessdoc/blob/main/Installation.md), and ensure English eng.traineddata is installed. The existing PC already has a portable installation under D:\EnterpriseKnowledgeRAGData\tools\tesseract; pip install alone does not provide that binary or language data. For another installation path, set TESSERACT_CMD locally and restart the API. TESSERACT_CMD points to the executable, not the language file.

Read-only checks for that existing portable installation, in PowerShell:

~~~powershell
& 'D:\EnterpriseKnowledgeRAGData\tools\tesseract\tesseract.exe' --version
& 'D:\EnterpriseKnowledgeRAGData\tools\tesseract\tesseract.exe' --list-langs --tessdata-dir 'D:\EnterpriseKnowledgeRAGData\tools\tesseract\tessdata'
~~~

The language list must contain eng for the default configuration. A new-machine OCR setup is a native dependency installation step; it was not reinstalled or revalidated on a clean machine during reporting.

An optional, explicit hosted-model check is:

~~~powershell
.\.venv\Scripts\python.exe -B scripts\check_hosted_llm.py --confirm-free-project --model gemini-3.5-flash-lite
~~~

That helper lists models and makes one small generation request if the model is returned. It consumes a request. The flag is user confirmation, not an independent billing/limit inspection. Do not run it repeatedly merely to start the application.

## H.4 Storage and cache locations on the demonstrated PC

| Local artifact | Final normal location / meaning |
|---|---|
| Checkout and .env | D:\EnterpriseKnowledgeRAG and its ignored .env |
| Working environment | D:\EnterpriseKnowledgeRAG\.venv |
| Embedded vectors/payloads | D:\EnterpriseKnowledgeRAGData\qdrant |
| Active metadata | D:\EnterpriseKnowledgeRAGData\metadata.db |
| Encoder/reranker snapshots | D:\EnterpriseKnowledgeRAGData\models |
| Portable local OCR | D:\EnterpriseKnowledgeRAGData\tools\tesseract |
| English OCR data | tools\tesseract\tessdata\eng.traineddata under that data directory |
| Legacy databases | Repository data/app_metadata.db, app_metadata_validation.db and eval_metadata.db; preserved, not substituted for complete active storage |
| Prior backups | Repository data/stage2a-backups/; preserved, potentially sensitive, ignored |
| Screenshots / audit evidence | Repository data/stage2e-validation/ and data/cleanup-audit/; ignored |
| Future test work | Repository data/test-runs/offline-* from the tracked runner; isolated from active storage |

Paths can be overridden; use matching QDRANT_PATH and LOCAL_METADATA_PATH. Do not aim a new client at an already-owned embedded directory or point normal startup at an incomplete legacy manifest.

## H.5 Safe interview demo

Use the tracked examples/moonbeam_demo_policy.md. It explicitly identifies itself as fictional and non-confidential. Do not use personal documents to demonstrate publicly.

1. Start API, then UI; check the connection indicator. Use **Add documents**.
2. Select the example, then **Index document**. A fresh isolated store historically produced two chunks/two vectors. A populated normal library may correctly show a duplicate receipt. Chunk count can change with configuration/version; do not hard-code a UI result as universal.
3. Return to **Ask workspace**.
4. Ask: **What is the Moonbeam daily travel reimbursement cap, and when must receipts be submitted?**
5. Expected facts: **INR 1,250 per day** and **within 7 calendar days after returning from a trip**.
6. Click the source button and compare both facts with the opened passage. The Markdown source might have a heuristic section label rather than the exact visually expected subheading; inspect text rather than relying on a section name.
7. Ask: **How many days of paid parental leave does Moonbeam offer?** The sample does not state this. Expected behavior is an explicit insufficient-information answer. This expected result was demonstrated earlier, but the system is not guaranteed to refuse every unsupported question.
8. Explain that each submitted question may use hosted quota. Starter cards only prepare drafts until submitted.
9. Re-upload to show idempotency. Restart the API only when no request is running, then check that document/vector/BM25 state returns. Do not delete real documents as part of an interview demo.

The latest retained fresh acceptance used this safe sample in **separate temporary storage**, exercised the actual browser/UI/API/local models/Gemini flow, and verified the two stated facts. Temporary test services/storage were stopped/removed afterward; the original normal knowledge base was preserved. This was not a replacement claim for the earlier actual-PDF fix.

## H.6 Tests actually run and what they prove

**Latest retained complete result (V3): 153 passed, 0 failed, 1 warning, 57.38 seconds.** The warning concerns Starlette/FastAPI TestClient's HTTPX integration. It is not a failed RAG test. No later suite run is claimed for this report-only task.

~~~powershell
Set-Location -LiteralPath 'D:\EnterpriseKnowledgeRAG'
.\.venv\Scripts\python.exe -B scripts\run_offline_tests.py -q
~~~

The tracked runner was also exercised on fifteen focused path/persistence checks before the complete cleanup suite. Earlier final-UI work ran thirteen focused UI checks; those are separate overlapping runs, not extra tests to add to the latest total.

| Test area | Verified coverage |
|---|---|
| Ingestion | Format detection, invalid/empty/oversize files, normalization, all four parsers, chunk IDs and metadata/page propagation. |
| PDF regression | Synthetic no-font/no-image outlined drawing reaches OCR/chunking; native text avoids OCR; alternate extractor fallback; mixed blank/text pages; corrupt/blank failures; missing OCR, timeout/language/empty-output handling; API 422 with no indexing writes; a real local OCR run on synthetic raster text. |
| Storage | Deterministic point IDs, vector payload/filter/search/delete; SQLite manifests, digest lookup, lifecycle updates and cascades. |
| Persistent lifecycle | Real temporary Qdrant/SQLite, mock embeddings, shared adapter identity, restart/child-process reopen, dense/BM25 recovery, duplicate repair, stale-point replacement, partial-write cleanup, retryable deletion, vector absence and paginated restoration. |
| Retrieval | BM25 matching/filter/removal, tiny-corpus IDF regression, actual cached embedding/reranker behavior, RRF arithmetic, multiple internal retrieval modes and filters. |
| Generation | Context formatting, deduplication/budget examples, prompt isolation, known mock answers/refusals, missing/wrong reference handling and exact source-index identity. |
| Hosted adapter | MockTransport endpoint/header contract; 401/403/404/429/500, timeout/network, missing key, wrong Gemini base, malformed response and fake-secret suppression. These do not consume quota. |
| API/UI | CRUD/status/query contracts; end-to-end API flow using mock generation; AppTest navigation, editable drafts without calls, duplicate receipt persistence, citation selection, insufficient-state persistence and sanitized errors/HTML-escaped passages. |
| Live acceptance | Separately recorded one Gemini request after a fresh real-model safe upload; evidence verified manually/read-only in the browser. The complete pytest suite itself is not 153 live Gemini calls. |

Some tests with “unit” names instantiate the real cached SentenceTransformer or cross-encoder; the full offline suite still requires those cached models. The persistence suite uses deterministic mock embeddings and no Hugging Face download. The real OCR test skips on a fresh machine without Tesseract; the retained all-pass/no-skip result is evidence for the configured PC, not every machine.

The runner redirects storage into ignored test work, clears the live key in its process, sets offline flags, disables extraneous pytest plugin autoload and installs Python audit hooks against network operations/protected writes. It permits the Windows asyncio internal socketpair implementation. This is a useful test guard, not an operating-system sandbox; custom Python audit hooks do not automatically become an equivalent guard inside every spawned/native process. Child tests inherit the isolated environment.

**Not run or not established:** fresh-clone install on a clean Windows machine; all supported Python versions; load/concurrent-user tests; exhaustive crash/power-loss recovery; large/hostile document resource tests; OCR language/layout accuracy benchmark; comprehensive accessibility or visual-regression automation; adversarial prompt-injection evaluation; semantic claim-support benchmark; independently inspected live billing/quota limits; fully validated alternative-provider deployments; final Docker execution.

The retrieval evaluation harness has ten synthetic labeled queries and calculates hit-style Recall@k, MRR and precision/latency measures using document/keyword heuristics. Those are not a large business-domain ground truth. No final current-commit evaluation output establishes numerical accuracy or a dense/BM25/reranker improvement claim. Its main routine writes to the **preserved data/eval_metadata.db** and force-reindexes fixtures, so do not run it blindly as a harmless read-only benchmark. A future change should isolate its database first.

## H.7 Measured disk use, and what was not measured

Logical file sizes read on 28 November by walking the named directories, deduplicating file identities for model/OCR trees, and summing installed PyMuPDF distribution files:

| Item | Bytes | Interpretation |
|---|---:|---|
| Combined D: retrieval-model cache | 183,435,046 | About 174.94 MiB; also agrees with retained model-disk-usage-final.json. |
| Encoder model cache subtree | 91,613,617 | Part of the combined cache, not an extra amount to add again. |
| Reranker model cache subtree | 91,821,234 | Part of the combined cache. The small combined remainder is cache metadata. |
| Portable Tesseract with English data | 105,947,238 | About 101.04 MiB; external to the virtual environment. |
| English traineddata | 4,113,088 | Included in the preceding OCR amount. |
| PyMuPDF installed distribution files | 55,602,731 | About 53.03 MiB; included in .venv, not additional to its total. |
| Retained OCR installer directory | 26,573,224 | About 25.34 MiB; not a per-request runtime download. It was preserved. |
| Historical working .venv inventory (V8) | 1,423,042,207 | 44,984 files unchanged during cleanup; not remeasured as a new clean installation. |

These are file-byte measurements, not download-transfer sizes, RAM requirements, peak RSS, disk allocation guarantees or alternative-model benchmarks. A smaller package download can expand into a larger installed footprint. No claim is made about total new-machine download time or a minimum RAM capacity proven by testing.

For scale intuition only: 384 float32 numbers occupy 1,536 bytes per raw vector, so 1,000 raw vectors would occupy about 1.46 MiB **before** payloads, database/index overhead and Python corpus copies. This is an arithmetic lower-bound estimate, not a measured total Qdrant footprint.

The UI has no extra decorative package, model or image download; its source/theme files are small. The Python/ML environment and models dominate disk use. No representative p50/p95 application latency, throughput, memory benchmark or reliability SLO has been established; a displayed single-request timer is not such a benchmark.

## H.8 Troubleshooting without deleting data

| Symptom | First checks |
|---|---|
| API port already in use | Reuse the running instance or stop the known owning project process. Do not kill all Python processes or change data paths at random. |
| Qdrant lock error | Ensure one API process owns the embedded directory; stop the appropriate old instance cleanly. Do not delete lock/storage files as a shortcut. |
| Startup manifest mismatch | Confirm the Qdrant/SQLite pair. Preserve both and originals/backups; no automatic legacy recovery is implemented. |
| Offline model load failure | Confirm configured names/cache directory and prepare snapshots in a setup terminal with network access before enabling offline flags. |
| PDF says no readable text | Distinguish native text, outlined/scanned pages, OCR binary/language availability, page size and timeout. A successful pip install alone is not OCR setup. |
| UI disconnected | Confirm Terminal 1, API URL/port and /health; use Refresh connection to invalidate the five-second metadata cache. |
| UI lacks final theme | Launch from checkout root with Streamlit >=1.62.0 and refresh; CSS loads from the UI module path, while native theme configuration depends on the project configuration location. |
| 401/403/404/429 from hosted service | Check the key locally, project permissions/model access and actual limits. Do not enable billing as an automatic troubleshooting step. |
| Query timeout | Distinguish local API timeout from hosted timeout; CPU cold model load and OCR can add work. Retrying a timed-out upload should first check whether it completed. |
| Unsupported answer appears confident | Open passages and compare claims. Reference verification alone is not semantic validation; report the failure rather than treating the badge as proof. |

# I. Complete tracked-file source guide

This inventory covers **every one of the 121 Git-tracked files at 89e807b**. It is grouped by purpose, not inferred from the folder tree alone. “Package marker” means the file establishes a Python namespace and adds no business feature. Test/helper files are retained for verification even when they are not imported during a normal UI request.

## I.1 Project configuration and documentation

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [.env.example](D:/EnterpriseKnowledgeRAG/.env.example) | Secret-free backend configuration template. Selects local storage, cached retrieval models, Gemini and OCR defaults; edit a separate local .env. Not a credential file. | Data/configuration/documentation; no Python entry points. |
| [.gitignore](D:/EnterpriseKnowledgeRAG/.gitignore) | Excludes secrets/runtime data/caches and explicitly re-includes src/storage Python sources. A packaging/privacy boundary, not encryption. | Data/configuration/documentation; no Python entry points. |
| [.streamlit/config.toml](D:/EnterpriseKnowledgeRAG/.streamlit/config.toml) | Native Atlas theme, 25 MB upload limit, minimal toolbar and usage-statistics setting. Read by Streamlit from project configuration; no retrieval logic. | Data/configuration/documentation; no Python entry points. |
| [ARCHITECTURE.md](D:/EnterpriseKnowledgeRAG/ARCHITECTURE.md) | Historical component/sequence diagrams and milestone descriptions. Useful rationale, but standalone-service or production claims must be checked against final code. | Data/configuration/documentation; no Python entry points. |
| [DECISIONS.md](D:/EnterpriseKnowledgeRAG/DECISIONS.md) | Architectural decision records for language, modular services, retrieval, storage, prompts and UI. Explains intent; not current benchmark evidence. | Data/configuration/documentation; no Python entry points. |
| [Dockerfile.api](D:/EnterpriseKnowledgeRAG/Dockerfile.api) | Historical Python API container recipe. Installs dependencies and copies src, but not native OCR/language data or the complete local setup; unused in the selected Windows flow. | Data/configuration/documentation; no Python entry points. |
| [Dockerfile.ui](D:/EnterpriseKnowledgeRAG/Dockerfile.ui) | Historical Streamlit container recipe. Copies src but not .streamlit/config.toml; do not claim it reproduces the final theme/setup without additional work. | Data/configuration/documentation; no Python entry points. |
| [IMPLEMENTATION_PLAN.md](D:/EnterpriseKnowledgeRAG/IMPLEMENTATION_PLAN.md) | Historical milestone plan. Its pending evaluation/deployment and completed labels are planning context, not proof of every advertised feature. | Data/configuration/documentation; no Python entry points. |
| [LEARNING_NOTES.md](D:/EnterpriseKnowledgeRAG/LEARNING_NOTES.md) | Historical implementation notes including evaluation/containerization. Keep for explanation; numerical or operational claims are not imported as final verified results. | Data/configuration/documentation; no Python entry points. |
| [PROJECT_SPEC.md](D:/EnterpriseKnowledgeRAG/PROJECT_SPEC.md) | Original functional/non-functional scope, including proposed comparison features. A specification, not evidence that comparison or production requirements are implemented. | Data/configuration/documentation; no Python entry points. |
| [README.md](D:/EnterpriseKnowledgeRAG/README.md) | Current entry instructions mixed with historical stage notes. Describes local persistent operation, Windows startup, OCR, Atlas and the safe demo. Resolve conflicts in favor of source and this evidence-qualified report. | Data/configuration/documentation; no Python entry points. |
| [docker-compose.yml](D:/EnterpriseKnowledgeRAG/docker-compose.yml) | Historical Qdrant/API/UI service deployment. Does not explicitly switch final QDRANT_MODE to server or fully provision final credentials/models/OCR/persistence. Retained, unvalidated for the final configuration. | Data/configuration/documentation; no Python entry points. |
| [pyproject.toml](D:/EnterpriseKnowledgeRAG/pyproject.toml) | Build/package metadata, Python >=3.11, runtime ranges, dev extras, src package discovery and pytest settings. Enables editable imports and reproducible test entry structure, not exact version locking. | Data/configuration/documentation; no Python entry points. |
| [requirements-dev.txt](D:/EnterpriseKnowledgeRAG/requirements-dev.txt) | Includes runtime requirements plus pytest, pytest-asyncio and pytest-cov. Development/verification, not an extra production service. | Data/configuration/documentation; no Python entry points. |
| [requirements.txt](D:/EnterpriseKnowledgeRAG/requirements.txt) | Runtime dependency ranges, including python-multipart, Streamlit >=1.62,<2 and PyMuPDF >=1.28.2,<2. Local environment installation input. | Data/configuration/documentation; no Python entry points. |

## I.2 Setup, evaluation and safe demo

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [evaluation/eval_retrieval.py](D:/EnterpriseKnowledgeRAG/evaluation/eval_retrieval.py) | Experimental four-mode retrieval benchmark with document/keyword relevance heuristics, hit-style Recall@k, precision, MRR and latency. Not normal API flow; main writes the preserved legacy eval_metadata.db and must be isolated before reuse. | is_chunk_relevant; evaluate_mode; main |
| [examples/moonbeam_demo_policy.md](D:/EnterpriseKnowledgeRAG/examples/moonbeam_demo_policy.md) | Fictional public demo input for upload, retrieval, supported facts and unsupported questions. Preserve this instead of using private material in interviews. | Data/configuration/documentation; no Python entry points. |
| [scripts/check_hosted_llm.py](D:/EnterpriseKnowledgeRAG/scripts/check_hosted_llm.py) | Optional explicit model discovery and one READY generation; requires user confirmation flag. Verifies response access, not billing status or exact project quota. | main |
| [scripts/prepare_models.py](D:/EnterpriseKnowledgeRAG/scripts/prepare_models.py) | Setup-only selected encoder/reranker snapshot download and cache byte accounting. Calls model_info/snapshot_download; not request-time generation and not a pinned-revision installer. | disk_bytes; main |
| [scripts/run_offline_tests.py](D:/EnterpriseKnowledgeRAG/scripts/run_offline_tests.py) | Canonical test launcher: isolated temp storage, empty process key, offline flags and audit guards. Keeps test work for inspection; not imported by normal upload/query. | protected; guard |

## I.3 Python package markers and placeholders

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [src/__init__.py](D:/EnterpriseKnowledgeRAG/src/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/api/__init__.py](D:/EnterpriseKnowledgeRAG/src/api/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/api/routes/__init__.py](D:/EnterpriseKnowledgeRAG/src/api/routes/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/comparison/__init__.py](D:/EnterpriseKnowledgeRAG/src/comparison/__init__.py) | Reserved package placeholder. Its docstring is not an implemented comparison, evaluation engine or utility feature; no upload/query logic. | Package marker; no business entry points. |
| [src/core/__init__.py](D:/EnterpriseKnowledgeRAG/src/core/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/evaluation/__init__.py](D:/EnterpriseKnowledgeRAG/src/evaluation/__init__.py) | Reserved package placeholder. Its docstring is not an implemented comparison, evaluation engine or utility feature; no upload/query logic. | Package marker; no business entry points. |
| [src/generation/__init__.py](D:/EnterpriseKnowledgeRAG/src/generation/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/indexing/__init__.py](D:/EnterpriseKnowledgeRAG/src/indexing/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/ingestion/__init__.py](D:/EnterpriseKnowledgeRAG/src/ingestion/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/ingestion/parsers/__init__.py](D:/EnterpriseKnowledgeRAG/src/ingestion/parsers/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/retrieval/__init__.py](D:/EnterpriseKnowledgeRAG/src/retrieval/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/storage/__init__.py](D:/EnterpriseKnowledgeRAG/src/storage/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/ui/__init__.py](D:/EnterpriseKnowledgeRAG/src/ui/__init__.py) | Package namespace marker; no runtime upload/query logic. | Package marker; no business entry points. |
| [src/utils/__init__.py](D:/EnterpriseKnowledgeRAG/src/utils/__init__.py) | Reserved package placeholder. Its docstring is not an implemented comparison, evaluation engine or utility feature; no upload/query logic. | Package marker; no business entry points. |

## I.4 API and core configuration

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [src/api/app.py](D:/EnterpriseKnowledgeRAG/src/api/app.py) | Creates FastAPI, error handlers, permissive CORS and routers; lifespan opens shared storage, restores BM25 and closes the adapter on shutdown. Entry point for Uvicorn. | lifespan; create_app |
| [src/api/dependencies.py](D:/EnterpriseKnowledgeRAG/src/api/dependencies.py) | Cached process-wide service factories and FastAPI injection wiring. Ensures index/retrieve/status use shared adapter/corpus; clears API-service caches on shutdown. | get_sqlite_store; get_qdrant_adapter; get_bm25_retriever; get_indexing_service; get_retrieval_service; get_generation_service; clear_service_caches |
| [src/api/routes/documents.py](D:/EnterpriseKnowledgeRAG/src/api/routes/documents.py) | Multipart upload and metadata list/get/delete routes. Delegates indexing to IndexingService and metadata to SQLite; no original-file archive or background job route. | upload_document; list_documents; get_document; delete_document |
| [src/api/routes/health.py](D:/EnterpriseKnowledgeRAG/src/api/routes/health.py) | Two basic liveness endpoints with application/version/time. Does not prove hosted-model or full storage readiness. | health_check; v1_health_check |
| [src/api/routes/query.py](D:/EnterpriseKnowledgeRAG/src/api/routes/query.py) | Validates question JSON, builds GenerationRequest and maps generation/citation/source/latency objects to the public response. Normal answer HTTP boundary. | query_knowledge_base |
| [src/api/routes/status.py](D:/EnterpriseKnowledgeRAG/src/api/routes/status.py) | Serialized storage connection/count comparison with local mode/path/BM25 and configured model labels. No live hosted-model probe. | get_knowledge_base_status |
| [src/api/schemas.py](D:/EnterpriseKnowledgeRAG/src/api/schemas.py) | Public Pydantic contracts for upload/document/query/citation/evidence/latency/status. Determines externally available controls and validation bounds. | DocumentUploadResponse; DocumentItemResponse; QueryApiRequest; CitationItem; SourceEvidenceItem; LatencyBreakdown; QueryApiResponse; KnowledgeBaseStatusResponse |
| [src/core/config.py](D:/EnterpriseKnowledgeRAG/src/core/config.py) | Checkout-anchored .env and path resolution; separate app/storage/model/OCR/LLM settings; cached aggregate. Used across backend and setup/test helpers. | data_directory; resolve_path; AppSettings; QdrantSettings — path, absolute_path; SQLiteSettings — absolute_path; EmbeddingSettings — absolute_cache; RerankerSettings — absolute_cache; LLMSettings; IngestionSettings; Settings; get_settings |
| [src/core/exceptions.py](D:/EnterpriseKnowledgeRAG/src/core/exceptions.py) | Domain exception hierarchy with HTTP codes, including unreadable-document 422 and provider/storage errors. Shapes route failures through AppError handling. | AppError; ConfigurationError; ValidationError; NotFoundError; IngestionError; UnreadableDocumentError; StorageError; RetrievalError; GenerationError |
| [src/core/logging.py](D:/EnterpriseKnowledgeRAG/src/core/logging.py) | Central stdout logging setup with level and format. Used by runtime modules; logging is not a comprehensive private-data redaction layer. | setup_logging |

## I.5 Ingestion

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [src/ingestion/chunker.py](D:/EnterpriseKnowledgeRAG/src/ingestion/chunker.py) | Groups page/section context and packs sentence/word units with bounded whole-unit overlap; deterministic chunk IDs. Character targets have the edge cases described in D. | StructureAwareChunker — generate_chunk_id, chunk_document |
| [src/ingestion/detector.py](D:/EnterpriseKnowledgeRAG/src/ingestion/detector.py) | File/path/byte validation, signatures, supported-extension map and SHA-256. First ingestion gate and digest source for duplicates. | DocumentDetector — compute_sha256, detect_and_validate |
| [src/ingestion/models.py](D:/EnterpriseKnowledgeRAG/src/ingestion/models.py) | Typed intermediate and final document/chunk structures, page/section metadata and DocumentType. Shared contract from parsing into indexing and recovery. | DocumentType; DocumentMetadata; ExtractedElement; ExtractedDocument; ChunkMetadata; DocumentChunk; ProcessedDocument |
| [src/ingestion/normalizer.py](D:/EnterpriseKnowledgeRAG/src/ingestion/normalizer.py) | Unicode/whitespace/control normalization and heading cleanup shared by parsers. Does not recognize document layout. | TextNormalizer — normalize_text, clean_section_title |
| [src/ingestion/parsers/base.py](D:/EnterpriseKnowledgeRAG/src/ingestion/parsers/base.py) | Abstract parse(content, metadata) contract. Allows format parsers to return a common ExtractedDocument. | BaseParser — parse |
| [src/ingestion/parsers/docx_parser.py](D:/EnterpriseKnowledgeRAG/src/ingestion/parsers/docx_parser.py) | python-docx paragraphs/headings and flattened tables. Used for Word upload; no Word page-number or exact table-interleaving reconstruction. | DOCXParser — parse |
| [src/ingestion/parsers/local_pdf_ocr.py](D:/EnterpriseKnowledgeRAG/src/ingestion/parsers/local_pdf_ocr.py) | Finds native Tesseract, renders/recognizes via in-memory PNG pipes, limits pixels/process time and emits safe OCR errors. No external OCR service. | find_tesseract; ocr_page |
| [src/ingestion/parsers/markdown_parser.py](D:/EnterpriseKnowledgeRAG/src/ingestion/parsers/markdown_parser.py) | Simple heading/list/fenced-code block heuristics over normalized Markdown. Not a complete Markdown AST renderer. | MarkdownParser — parse |
| [src/ingestion/parsers/pdf_parser.py](D:/EnterpriseKnowledgeRAG/src/ingestion/parsers/pdf_parser.py) | Per-page pypdf → PyMuPDF → conditional local OCR; records extraction method/counts and preserves page attribution. Converts unreadability into a client error. | PDFParser — parse, _extract_pages |
| [src/ingestion/parsers/txt_parser.py](D:/EnterpriseKnowledgeRAG/src/ingestion/parsers/txt_parser.py) | UTF-8/Latin-1 text, blank-line paragraphs and heuristic headings. Plain-text upload path. | TXTParser — parse |
| [src/ingestion/pipeline.py](D:/EnterpriseKnowledgeRAG/src/ingestion/pipeline.py) | Selects parser, creates document metadata/ID, executes extraction and chunking, returns ProcessedDocument. No vector writes in this layer. | IngestionPipeline — process_file, process_bytes |

## I.6 Indexing and storage

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [src/indexing/models.py](D:/EnterpriseKnowledgeRAG/src/indexing/models.py) | IndexingResult contract carrying actual counts, duplicate/status and duration from service to route/UI. | IndexingResult |
| [src/indexing/recovery.py](D:/EnterpriseKnowledgeRAG/src/indexing/recovery.py) | Validates persistent manifests against actual payload/text/vectors before rebuilding BM25 at startup. Rejects incomplete legacy-only state. | restore_bm25 |
| [src/indexing/service.py](D:/EnterpriseKnowledgeRAG/src/indexing/service.py) | Coordinates checksum completeness checks, ingestion, embedding, SQLite state, Qdrant upsert and BM25; supports Python force reindex and compensating cleanup/delete. | IndexingService — index_file, index_bytes, _complete_duplicate, delete_document |
| [src/storage/coordination.py](D:/EnterpriseKnowledgeRAG/src/storage/coordination.py) | Shared reentrant lock/decorator serializing protected operations inside one API process. Does not coordinate multiple workers or provide a distributed transaction. | synchronized |
| [src/storage/embeddings.py](D:/EnterpriseKnowledgeRAG/src/storage/embeddings.py) | Lazy cached local SentenceTransformer encoding, model-reported dimension and batch vectors. Used both for indexing and query embedding. | EmbeddingService — _get_model, dimension, embed_text, embed_chunks; get_embedding_service |
| [src/storage/qdrant_adapter.py](D:/EnterpriseKnowledgeRAG/src/storage/qdrant_adapter.py) | Explicit storage-mode construction, collection/search/upsert/delete, stable point IDs and paginated persisted chunk/vector reads. Authoritative persisted chunk text for recovery. | QdrantAdapter — close, persisted_chunks, generate_point_id, check_health, …, upsert_chunks, delete_document_chunks, search_vectors, count_vectors |
| [src/storage/sqlite_metadata.py](D:/EnterpriseKnowledgeRAG/src/storage/sqlite_metadata.py) | WAL/foreign-key SQL manifests and lifecycle repository with per-operation connections. Stores metadata/chunk identities, not chunk text. | SQLiteMetadataStore — _get_connection, init_db, record_document, update_document_status, …, is_document_indexed, count_documents, count_chunks, delete_document |

## I.7 Retrieval and generation

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [src/generation/citations.py](D:/EnterpriseKnowledgeRAG/src/generation/citations.py) | Regex parsing of document and source-index tags, then reference matching against supplied blocks. No claim entailment/factual verification. | CitationExtractor — extract_citations; CitationVerifier — verify_citations |
| [src/generation/context.py](D:/EnterpriseKnowledgeRAG/src/generation/context.py) | Builds labeled source blocks, deduplicates IDs and applies a character budget/optional best-score sufficiency check. First-block budget exception is implemented behavior. | ContextEngineer — build_context |
| [src/generation/models.py](D:/EnterpriseKnowledgeRAG/src/generation/models.py) | Context/citation/generation request-response schemas and defaults, including flags that must not be mistaken for semantic truth. | Citation; ContextBlock; EngineeredContext; GenerationRequest; GenerationResponse |
| [src/generation/prompts.py](D:/EnterpriseKnowledgeRAG/src/generation/prompts.py) | Grounding/refusal/citation system instructions and two-message prompt assembly. Context/question are delimited, without a proven prompt-injection defense. | PromptBuilder — build_messages |
| [src/generation/providers/__init__.py](D:/EnterpriseKnowledgeRAG/src/generation/providers/__init__.py) | Provider factory and exports. Chooses mock or compatible HTTP adapter; a provider label alone is not complete vendor-specific integration. | get_llm_provider |
| [src/generation/providers/base.py](D:/EnterpriseKnowledgeRAG/src/generation/providers/base.py) | Abstract provider properties, generate and check_health. Keeps generation service independent of vendor HTTP details. | BaseLLMProvider — provider_name, model_name, generate, check_health |
| [src/generation/providers/mock_provider.py](D:/EnterpriseKnowledgeRAG/src/generation/providers/mock_provider.py) | Deterministic fixture-oriented answers/refusals for tests. Does not establish Gemini accuracy or production-domain generalization. | MockLLMProvider — provider_name, model_name, generate, check_health |
| [src/generation/providers/openai_provider.py](D:/EnterpriseKnowledgeRAG/src/generation/providers/openai_provider.py) | HTTPX compatible chat adapter, official Gemini base enforcement, key/header use, response validation and sanitized status/transport failures. No OpenAI SDK required. | OpenAIProvider — provider_name, model_name, generate, check_health |
| [src/generation/service.py](D:/EnterpriseKnowledgeRAG/src/generation/service.py) | Question orchestration: hybrid retrieval, context, deterministic no-context refusal, hosted/mock generation, citation checks and latency/flags. | GenerationService — generate |
| [src/retrieval/bm25.py](D:/EnterpriseKnowledgeRAG/src/retrieval/bm25.py) | Tokenization, in-memory corpus rebuilding, positive-match sparse search and removal/filtering. Populated on upload and from Qdrant at startup. | BM25Retriever — tokenize, index_document, index_chunks, remove_document, clear, count_chunks, retrieve |
| [src/retrieval/dense.py](D:/EnterpriseKnowledgeRAG/src/retrieval/dense.py) | Local query embedding plus Qdrant payload search mapped into ScoredChunk. Semantic branch before fusion. | DenseRetriever — retrieve |
| [src/retrieval/fusion.py](D:/EnterpriseKnowledgeRAG/src/retrieval/fusion.py) | Rank-only deduplicating dense/BM25 merge by chunk ID using smoothing 60. Candidate ordering before cross-encoder. | ReciprocalRankFusion — fuse |
| [src/retrieval/models.py](D:/EnterpriseKnowledgeRAG/src/retrieval/models.py) | Retrieval modes/filter/request, ScoredChunk and response/timing models. Some controls are internal only, not public question fields. | RetrievalMode; RetrievalFilter — to_dict; RetrievalRequest; ScoredChunk; RetrievalResponse |
| [src/retrieval/reranker.py](D:/EnterpriseKnowledgeRAG/src/retrieval/reranker.py) | Lazy local CrossEncoder pair scoring and final top-k ordering. Adds CPU inference after candidate fusion. | CrossEncoderReranker — _get_model, rerank; get_cross_encoder_reranker |
| [src/retrieval/service.py](D:/EnterpriseKnowledgeRAG/src/retrieval/service.py) | Runs requested internal retrieval mode; normal hybrid path executes dense then BM25 sequentially, RRF and reranking under the shared lock. | RetrievalService — retrieve |

## I.8 Final frontend

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [src/ui/api_client.py](D:/EnterpriseKnowledgeRAG/src/ui/api_client.py) | Credential-free localhost HTTP boundary with upload/query timeouts and safe generic error fallback. Returns success/data/error objects to the UI. | APIClient — request, status, documents, upload, query |
| [src/ui/app.py](D:/EnterpriseKnowledgeRAG/src/ui/app.py) | Final Atlas Streamlit entry: navigation, cached metadata, upload/status receipts, draft questions, chat/session state, evidence buttons/panels and error presentation. | load_workspace; refresh_workspace; open_library; prepare_question; select_source; clear_conversation; render_answer |
| [src/ui/presentation.py](D:/EnterpriseKnowledgeRAG/src/ui/presentation.py) | HTML escaping, source-card fragments and evidence-state label selection. Prevents source/section strings from being treated as raw custom HTML. | safe; source_card; answer_state |
| [src/ui/styles.css](D:/EnterpriseKnowledgeRAG/src/ui/styles.css) | Local typography, colors, layout, source/answer styles, visible focus, responsive rules and reduced-motion-aware CSS transitions. No animation library or remote image. | Data/configuration/documentation; no Python entry points. |

## I.9 Test infrastructure and safe fixtures

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [tests/__init__.py](D:/EnterpriseKnowledgeRAG/tests/__init__.py) | Test package marker for discovery/import organization; not used by normal requests. | Package marker; no business entry points. |
| [tests/conftest.py](D:/EnterpriseKnowledgeRAG/tests/conftest.py) | Environment snapshot/restore, cached-settings clearing and FastAPI test fixtures. Used by tests, not normal requests. | Representative checks: test_settings. |
| [tests/fixtures/documents/employee_handbook.md](D:/EnterpriseKnowledgeRAG/tests/fixtures/documents/employee_handbook.md) | Synthetic Markdown input for parsing, indexing, retrieval, mock generation and evaluation. Not a user-upload archive. | Data/configuration/documentation; no Python entry points. |
| [tests/fixtures/documents/it_security_policy.pdf](D:/EnterpriseKnowledgeRAG/tests/fixtures/documents/it_security_policy.pdf) | Synthetic searchable PDF exercising pages, extraction, indexing and security-policy evidence. Existing native-text regression input; not a personal PDF. | Data/configuration/documentation; no Python entry points. |
| [tests/fixtures/documents/leave_policy.docx](D:/EnterpriseKnowledgeRAG/tests/fixtures/documents/leave_policy.docx) | Synthetic Word policy exercising heading extraction, indexing and cited leave answers. Binary fixture, not the private document. | Data/configuration/documentation; no Python entry points. |
| [tests/fixtures/documents/remote_work_policy.txt](D:/EnterpriseKnowledgeRAG/tests/fixtures/documents/remote_work_policy.txt) | Synthetic plain-text policy used for exact-term and stipend evidence checks. Test/demo data, not runtime code. | Data/configuration/documentation; no Python entry points. |
| [tests/fixtures/eval_dataset.json](D:/EnterpriseKnowledgeRAG/tests/fixtures/eval_dataset.json) | Ten synthetic query/document/section/keyword targets for the separate retrieval evaluation harness. Heuristic labels, not a broad validated enterprise benchmark. | Data/configuration/documentation; no Python entry points. |
| [tests/integration/__init__.py](D:/EnterpriseKnowledgeRAG/tests/integration/__init__.py) | Test package marker for discovery/import organization; not used by normal requests. | Package marker; no business entry points. |
| [tests/unit/__init__.py](D:/EnterpriseKnowledgeRAG/tests/unit/__init__.py) | Test package marker for discovery/import organization; not used by normal requests. | Package marker; no business entry points. |

## I.10 Integration test files

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [tests/integration/test_api_e2e.py](D:/EnterpriseKnowledgeRAG/tests/integration/test_api_e2e.py) | API upload/status/query/refusal/delete lifecycle across four fixture formats with real local retrieval models and mock LLM. Verification-only; no normal request-time import. | Representative checks: test_full_rag_application_e2e_lifecycle. |
| [tests/integration/test_generation.py](D:/EnterpriseKnowledgeRAG/tests/integration/test_generation.py) | Grounded leave/security fixture answers and refusal through mock generation; citations/context/timing fields. Verification-only; no normal request-time import. | Representative checks: test_generation_leave_policy_answer_and_citations, test_generation_it_security_answer_and_citations, test_generation_unanswerable_question_fallback. |
| [tests/integration/test_health.py](D:/EnterpriseKnowledgeRAG/tests/integration/test_health.py) | Both liveness routes and custom domain exception response contracts. Verification-only; no normal request-time import. | Representative checks: test_health_endpoint, test_v1_health_endpoint, test_custom_exception_handling. |
| [tests/integration/test_indexing.py](D:/EnterpriseKnowledgeRAG/tests/integration/test_indexing.py) | Four-format indexing, duplicate handling, forced reindex and real-vector similarity checks. Verification-only; no normal request-time import. | Representative checks: test_index_all_four_sample_documents, test_indexing_idempotency_duplicate_handling, test_indexing_force_reindex; additional cases in this file. |
| [tests/integration/test_local_persistence.py](D:/EnterpriseKnowledgeRAG/tests/integration/test_local_persistence.py) | Temporary real storage plus mock embeddings: startup/reopen/child process, dense/BM25 persistence, duplicates, partial writes/deletion, vector presence, locks and pagination. Verification-only; no normal request-time import. | Representative checks: test_api_upload_hybrid_restart_duplicate_delete, test_reindex_replaces_stale_chunks_and_failed_embedding_preserves_prior_index, test_metadata_without_vectors_is_not_recovered_and_startup_releases_lock; additional cases in this file. |
| [tests/integration/test_retrieval.py](D:/EnterpriseKnowledgeRAG/tests/integration/test_retrieval.py) | Actual cached encoder/reranker, hybrid and alternate modes, exact keyword and metadata filtering on fixtures. Verification-only; no normal request-time import. | Representative checks: test_hybrid_retrieval_leave_policy, test_hybrid_retrieval_exact_keyword_stipend, test_dense_only_mode; additional cases in this file. |

## I.11 Unit and UI test files

| File | Purpose and flow role | Important classes/functions or checks |
|---|---|---|
| [tests/unit/test_api_documents.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_api_documents.py) | Isolated upload/list/get/delete contracts and invalid extension/empty input. Verification-only; no normal request-time import. | Representative checks: test_upload_valid_markdown_document, test_upload_unsupported_file_extension, test_upload_empty_file; additional cases in this file. |
| [tests/unit/test_api_query.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_api_query.py) | Mock-RAG query success, validation and insufficient-information response contracts. Verification-only; no normal request-time import. | Representative checks: test_query_endpoint_successful_grounded_answer, test_query_endpoint_empty_question_validation, test_query_endpoint_unanswerable_question_fallback. |
| [tests/unit/test_api_status.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_api_status.py) | Status fields/counts with isolated storage; healthy/degraded accepted as appropriate. Verification-only; no normal request-time import. | Representative checks: test_status_endpoint_metrics. |
| [tests/unit/test_bm25.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_bm25.py) | Tokenizer, matches, empty corpus/query, deletion and metadata filters. Verification-only; no normal request-time import. | Representative checks: test_bm25_tokenization, test_bm25_index_and_retrieve, test_bm25_empty_query_and_empty_corpus; additional cases in this file. |
| [tests/unit/test_citations.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_citations.py) | Tag extraction, valid source matching and unknown-document rejection. Verification-only; no normal request-time import. | Representative checks: test_citation_extractor_standard_and_section_formats, test_citation_verifier_valid_sources, test_citation_verifier_detects_hallucinated_document. |
| [tests/unit/test_config.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_config.py) | Configuration defaults, process-environment overrides and cached settings singleton. Verification-only; no normal request-time import. | Representative checks: test_default_settings, test_env_override_settings, test_get_settings_singleton. |
| [tests/unit/test_context_engineering.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_context_engineering.py) | Source order/formatting, ID deduplication, example character budgets and empty context. Verification-only; no normal request-time import. | Representative checks: test_context_engineer_ranking_preservation_and_formatting, test_context_engineer_deduplication, test_context_engineer_budget_enforcement; additional cases in this file. |
| [tests/unit/test_demo_regressions.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_demo_regressions.py) | Tiny-corpus BM25, wrong filename/page/section, uncited answers and exact source-index identity. Verification-only; no normal request-time import. | Representative checks: test_bm25_finds_matching_terms_in_a_tiny_corpus, test_citations_do_not_verify_a_wrong_page_section_or_partial_filename, test_uncited_substantive_answers_are_not_labelled_grounded; additional cases in this file. |
| [tests/unit/test_demo_ui.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_demo_ui.py) | AppTest uncited-reference warning and mocked provider outage visibility. Verification-only; no normal request-time import. | Representative checks: test_ui_shows_missing_references_or_provider_outage. |
| [tests/unit/test_dense_retrieval.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_dense_retrieval.py) | Actual cached embedding semantic retrieval, empty input and filtering in memory. Verification-only; no normal request-time import. | Representative checks: test_dense_retrieval_semantic_match, test_dense_retrieval_empty_query, test_dense_retrieval_filtering. |
| [tests/unit/test_embeddings.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_embeddings.py) | Actual cached encoder dimension, single/batch/empty vectors and distinct text outputs. Verification-only; no normal request-time import. | Representative checks: test_embedding_service_dimension, test_embed_single_text, test_embed_empty_text; additional cases in this file. |
| [tests/unit/test_exceptions.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_exceptions.py) | Domain status-code and details propagation checks. Verification-only; no normal request-time import. | Representative checks: test_exception_status_codes, test_exception_details. |
| [tests/unit/test_fusion.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_fusion.py) | RRF rank arithmetic, merged metadata and candidate limits. Verification-only; no normal request-time import. | Representative checks: test_rrf_fusion_calculation_and_ranking, test_rrf_candidate_limit. |
| [tests/unit/test_hosted_provider.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_hosted_provider.py) | MockTransport Gemini endpoint/header, provider/transport failures, wrong endpoint/missing key, malformed replies, quota propagation and fake-secret suppression. Verification-only; no normal request-time import. | Representative checks: test_gemini_uses_official_chat_endpoint, test_http_errors_are_useful_and_do_not_echo_secrets, test_transport_errors_do_not_echo_exception_details; additional cases in this file. |
| [tests/unit/test_ingestion.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_ingestion.py) | Detector/normalizer/parsers/chunker/pipeline over safe fixtures, corrupt/oversize inputs, IDs and attribution. Verification-only; no normal request-time import. | Representative checks: test_detect_supported_formats, test_reject_unsupported_extensions, test_reject_empty_document; additional cases in this file. |
| [tests/unit/test_insufficient_context.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_insufficient_context.py) | Numerical relevance rejection and deterministic no-context generation fallback. Verification-only; no normal request-time import. | Representative checks: test_context_engineer_relevance_threshold, test_generation_service_empty_context_fallback. |
| [tests/unit/test_llm_providers.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_llm_providers.py) | Mock provider answers/health and provider-factory adapter selection. Verification-only; no normal request-time import. | Representative checks: test_mock_llm_provider_deterministic_answer, test_provider_factory. |
| [tests/unit/test_logging.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_logging.py) | Logger name, level and default setup contract. Verification-only; no normal request-time import. | Representative checks: test_setup_logging_returns_logger, test_setup_logging_default_level. |
| [tests/unit/test_pdf_ocr.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_pdf_ocr.py) | Synthetic outlined/native/raster PDF regressions, alternate extraction, page attribution, OCR failure handling and API 422 without storage writes; real synthetic OCR test when engine exists. Verification-only; no normal request-time import. | Representative checks: test_outlined_page_reaches_ocr_and_chunker, test_native_text_never_invokes_ocr, test_mupdf_fallback_before_ocr; additional cases in this file. |
| [tests/unit/test_portable_paths.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_portable_paths.py) | Checkout-relative and explicit external storage from other working directories, Windows PATH collision and relocated checkout .env discovery. Verification-only; no normal request-time import. | Representative checks: test_relative_paths_are_anchored_to_checkout, test_external_paths_open_from_different_working_directories, test_default_external_directory_does_not_depend_on_checkout; additional cases in this file. |
| [tests/unit/test_prompts.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_prompts.py) | Two-message system/context/question separation and internal override behavior. Verification-only; no normal request-time import. | Representative checks: test_prompt_builder_structure_isolation, test_prompt_builder_system_prompt_override. |
| [tests/unit/test_qdrant_adapter.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_qdrant_adapter.py) | In-memory collection, deterministic UUIDs, payload/vector search, equality filter and deletion. Verification-only; no normal request-time import. | Representative checks: test_ensure_collection, test_deterministic_point_ids, test_upsert_chunks_and_count; additional cases in this file. |
| [tests/unit/test_reranker.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_reranker.py) | Actual cached cross-encoder relevant-passage ordering and empty input. Verification-only; no normal request-time import. | Representative checks: test_reranker_reordering, test_reranker_empty_inputs. |
| [tests/unit/test_sqlite_metadata.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_sqlite_metadata.py) | Temporary metadata/chunk SQL, checksum, lifecycle, retrieval and foreign-key cascading deletion. Verification-only; no normal request-time import. | Representative checks: test_record_document_and_retrieve, test_get_document_by_checksum, test_is_document_indexed; additional cases in this file. |
| [tests/unit/test_workspace_ui.py](D:/EnterpriseKnowledgeRAG/tests/unit/test_workspace_ui.py) | Offline AppTest drafts without generation, citation selection, long-name duplicate receipts, persistent insufficiency, HTML escaping, API errors and actual multipart bytes. Verification-only; no normal request-time import. | Representative checks: test_starter_prepares_draft_without_live_query, test_citation_opens_exact_source_and_keeps_answer, test_library_navigation_and_persistent_duplicate_receipt; additional cases in this file. |

**Inventory check:** 121 tracked files represented once each; no file is omitted because it is a fixture, package marker, historical document or unused-at-runtime verification helper.


Local-only artifacts such as .env, .venv, databases, downloaded models, backups, screenshots, scratch helpers, installed egg-info and generated verification output are intentionally not mixed into this tracked-file inventory. Their roles and protection boundaries are described in G and H. The new PROJECT_TECHNICAL_REPORT.md is the documentation deliverable of this task, not an omitted file from the inspected commit.


# J. Interview preparation

## J.1 Two-minute explanation

*Suggested spoken version; timing depends on speaking pace, not a measured application duration.*

“I built a local knowledge assistant that answers questions from uploaded documents and lets the user inspect the source passages. The problem is that useful information is spread across files, while a general chatbot may answer from its training rather than the actual policy.

The application runs as a Streamlit interface and a FastAPI backend on Windows. It supports PDF, Word, text and Markdown. The backend validates the file, extracts and normalizes text, splits it into passages, and creates local 384-dimensional embeddings. Qdrant stores the vectors and passage text; SQLite tracks document state and chunk identities.

At question time I combine two types of search: dense retrieval for similar meaning, and BM25 for exact words. Reciprocal-rank fusion merges their ranked lists, and a local cross-encoder reranks a small candidate set. The selected passages and question are sent to hosted Gemini through a compatible HTTP adapter.

The response includes citations and source passages. I verify that references map to the supplied context, but I do not claim that a valid citation automatically makes every statement true. The UI makes evidence inspection explicit and distinguishes insufficient information.

A real PDF failure taught me that visible letters may be vector drawings rather than selectable text. I added conditional local OCR instead of sending the full document to an external OCR service.

The final local workflow and restart behavior were tested, with 153 tests passing in the retained full run. This is an interview-ready local prototype, not a secure multi-tenant deployment. The main limitations are imperfect retrieval/OCR, hosted-model quota and privacy, and single-process storage/concurrency.”

## J.2 Five-minute technical walkthrough

*Use this as an outline for a deeper explanation rather than memorizing every class name.*

**Start with the boundary.** “The browser talks to Streamlit, and Streamlit calls FastAPI on localhost. Business logic and model access live behind the API. I kept this separation so storage/retrieval can be tested without UI interactions, and another frontend could reuse the same API. The cost is two processes and explicit timeouts.”

**Explain one upload.** “The API checks extension, bytes and size. A detector checks basic signatures, then the appropriate parser produces normalized text and structural elements. The chunker preserves page/section context and targets 512-character chunks with whole-unit overlap. IDs are deterministic: file digest, document identity, chunk hash and UUID point identity. This gives a stable basis for duplicate detection.”

**Explain the storage decision.** “Embeddings are produced locally by all-MiniLM-L6-v2. Embedded Qdrant keeps vectors plus chunk text and source metadata. SQLite stores manifests, checksums and lifecycle state. BM25 is a RAM index rebuilt from Qdrant payload text after restart. They have different responsibilities, but that means I must coordinate them. A process-local lock serializes index/retrieval operations, and compensating cleanup handles partial writes. I do not describe that as one atomic distributed transaction.”

**Explain the question pipeline.** “The question is embedded with the same model used for chunks. Dense search helps with wording differences; BM25 keeps exact vocabulary useful. I combine ranks rather than raw scores because cosine and BM25 scores are on different scales. The normal candidate pool is at least twenty. The cross-encoder evaluates question/passage pairs and selects the final top passages. All retrieval models stay local.”

**Explain context and generation.** “The context builder labels passages and their document/page/chunk identity. It has character budgeting and deduplication, not exact provider token accounting. The prompt asks Gemini to answer only from those passages and refuse when evidence is absent. The HTTP adapter handles authentication, quota, unavailable model, network and timeout errors without forwarding raw provider details. Gemini is proprietary and external; the two downloadable retrieval models are separate from it.”

**Explain verification honestly.** “Citation parsing checks that the generated references map to provided context. That is structural verification. I also manually checked the demo's actual facts against the opened evidence. An irrelevant passage with a valid label, or one correctly cited sentence alongside uncited claims, can still be misleading. That is why the UI's wording matters.”

**Finish with learning and limits.** “A PDF with outlined letters required OCR even though it was neither a normal searchable PDF nor an embedded scanned image. Restart testing also exposed why SQLite document names alone cannot recover lost vector/text content. The final suite passed 153 tests; local acceptance used real models and one Gemini request with safe content. Next I would strengthen context/citation edge cases, fingerprint models and data revisions, isolate evaluation state, and add authentication and broader operational controls before considering shared deployment.”

## J.3 One precise end-to-end example

Use the non-confidential Moonbeam sample, not a private document.

| Step | Concrete operation | Object/data to explain |
|---|---|---|
| Upload | Browser → Streamlit → multipart POST | Original safe sample bytes and filename; UI does not expose a provider key. |
| Validate | Route and DocumentDetector | Extension, byte size/signature and SHA-256. |
| Parse | MarkdownParser | Heading/list/paragraph elements; normalized policy text. |
| Chunk | StructureAwareChunker | Text passages with section/source metadata and stable IDs. |
| Embed | EmbeddingService | A 384-value normalized vector per passage; actual batch model execution is local. |
| Store | IndexingService + repositories | SQLite processing/indexed state; Qdrant vectors/text; BM25 updated. |
| Ask | UI → POST /api/v1/query | Current question and top_k; no prior chat transcript. |
| Retrieve | DenseRetriever + BM25Retriever | Semantic and keyword candidate lists with chunk IDs/scores. |
| Fuse | ReciprocalRankFusion | Sum reciprocal rank contributions; merge shared chunk identities. |
| Rerank | CrossEncoderReranker | Joint query/text scores for the smaller fused candidate pool. |
| Build context | ContextEngineer | [SOURCE N] labels plus document, page/section and text. |
| Prompt | PromptBuilder | Grounding/refusal rules separated from user context/question. |
| Generate | OpenAIProvider configured for Gemini | HTTPS chat request; Gemini produces the answer from supplied material if it follows the instructions. |
| Verify references | CitationExtractor + CitationVerifier | Recognized tags matched to exact available attribution constraints. |
| Display/check | API schemas + render_answer | INR 1,250 per day and 7 calendar days after return; open the passage and check both facts. |

The retained fresh run produced two chunks/two vectors and one supported answer. Those counts describe that fixture/configuration, not a universal property of Markdown documents.

## J.4 Challenging questions and defensible answers

### 1. Why RAG instead of simply asking Gemini?

The model would otherwise lack a dependable connection to the current local documents. RAG supplies selected evidence at request time and makes attribution possible. Its success still depends on extraction, retrieval and model compliance; it does not automatically make answers correct.

### 2. Why not fine-tune a model on the documents?

Fine-tuning changes model weights through training. It is useful for some behavior/style/domain tasks, but it is not a simple substitute for retrieving changing document facts and showing exact sources. This project has no training pipeline, training data budget or local generative-model requirement. Retrieval fits updateable files and traceable evidence more directly. A combined tuned-plus-RAG system is possible future work, not necessary to claim here.

### 3. Why hybrid retrieval?

Dense vectors can match meaning across wording changes; keyword search can preserve exact names, codes and terms. They fail differently. Combining them is a plausible recall strategy and works on the supplied tests, but I have not established a controlled final-dataset improvement percentage over dense-only search.

### 4. Why RRF instead of adding similarity scores?

Dense cosine and BM25 raw scores are not calibrated on a shared scale. RRF uses positions in each ranked list, avoiding an arbitrary direct sum. It sacrifices score magnitude and depends on the candidate pool/smoothing choice; it is a defensible baseline, not the only fusion method.

### 5. Why rerank after fusion?

A cross-encoder processes the query and passage together, enabling finer pair relevance than independently stored embeddings. Doing this only for a small candidate set limits CPU work. It cannot rescue a passage that never enters the candidate pool. I would evaluate with and without reranking before claiming a general accuracy/latency benefit.

### 6. Why embedded Qdrant?

It provides persistent vectors and useful payload operations in the API process, removing a separate service and Docker requirement. The trade-off is one directory owner/process and limited scale. Qdrant server mode is a path for redesigning deployment, but changing only one setting is not a complete multi-worker solution.

### 7. Why store metadata separately in SQLite?

SQL manifests make checksums, lifecycle states, document listings and consistency checks explicit. Qdrant retains text needed for vector and BM25 operations. The cost is cross-store coordination without a shared transaction. An alternative is storing everything in one database and adapting the access patterns.

### 8. Why is BM25 rebuilt on startup?

Its current index is in memory. The reliable text source is Qdrant's persisted payloads, validated against SQLite chunk identities and actual vectors. Rebuilding avoids claiming that metadata is content, but it means startup time/memory grow with the corpus.

### 9. What does a vector contain, and why 384 dimensions?

It contains learned numeric features of text, not words in an inspectable table or a guaranteed answer. The selected model produces 384 dimensions. The number is the model's design, not a parameter I invented or a proof of domain quality. The model card and actual embedding tests support that dimension.

### 10. What happens on duplicate upload or changed chunk settings?

The checksum lookup checks persisted completeness before skipping and refreshes BM25. Identical bytes do not create duplicate vectors. But chunk/model configuration is not part of that fingerprint, so a new configuration does not automatically reindex identical input. Forced reindex exists in the Python service, not as a public UI option.

### 11. What happens if the API crashes between Qdrant and SQLite writes?

There is no single transaction across both. Normal failures attempt compensation; an abrupt crash may leave incomplete state. Startup consistency checks then reject unsupported recovery, or status shows a non-indexed lifecycle problem. I preserve original documents and matched backups rather than infer recovery from counts.

### 12. Why did the real PDF need OCR if it was not a scan?

Its letters were vector outlines, so they looked like text but had no extractable text objects. Native text extraction returned nothing. Rendering those shapes and recognizing their appearance locally solved that failure. OCR is a fallback for such pages, not an always-on replacement for text extraction.

### 13. How do you limit hallucinations?

I retrieve relevant passages, constrain the prompt, request a refusal when evidence is absent, reject empty/threshold-failing context and verify recognized references. I also expose evidence for a reader to inspect. These reduce some failure modes; none proves semantic truth. The UI threshold is disabled and the model can still make unsupported claims.

### 14. Does a verified citation prove the answer?

No. It proves a recognized reference maps to one of the context blocks under parsed constraints. It does not prove that every generated claim follows from that passage, that all claims were cited, or that the source itself is correct.

### 15. Why Gemini, and is it open-source?

It provided working hosted answer generation through a compatible API, avoiding local generative-model deployment. Gemini is proprietary and is not an open-weight model. The local retrieval models are different downloadable models. If open-weight generation is required, I would evaluate a suitable hosted alternative such as Groq and verify its model access/license/quota before switching.

### 16. How do you know it is really free?

I can show that the configured model responded and that the application does not provision billing or buy credits. That does not independently prove the account's billing state or numeric free allowance. The owning project's actual AI Studio tier/limits must be checked. I do not quote a public limit as this user's verified quota.

### 17. Is all document data private because the app is local?

No. OCR and retrieval are local, but the question and selected passage text/attribution go to Gemini. There is no automatic personal-data redaction. Local storage and .env are also not application-encrypted. For fully local generation, the architecture and compute/storage needs would change.

### 18. Why not one Streamlit script for everything?

That could reduce process count and code boundaries for a smaller prototype. Separating the API allowed independent schemas/tests, storage lifecycle ownership, Swagger inspection and future frontend replacement. It adds localhost HTTP overhead and operational steps; I chose clarity/reuse rather than claiming it is always faster.

### 19. Can I run several API workers for scale?

Not against the same embedded directory. The Python lock is process-local and Qdrant local ownership is exclusive. Multi-process deployment needs shared/server storage, corpus/retrieval coordination and an ingestion concurrency design, not just a worker-count increase.

### 20. What did the test count actually establish?

The retained 153-case suite exercised parsing, local model behavior, temporary storage, restart/failure contracts and UI state. Mocked provider tests verified error behavior without quota. Separate browser acceptance verified a real hosted answer. The count is not proof of comprehensive security, accuracy, performance or every possible PDF.

### 21. What is the largest unresolved engineering risk?

For answer trust, structurally valid references can still accompany unsupported facts. For operations, cross-store state and single-process blocking constrain growth. For sharing with real users, missing authentication/access control and external passage disclosure must be addressed before exposure.

### 22. How would you evaluate it properly?

Use a representative, non-confidential domain corpus with document/chunk relevance labels and answerable/unanswerable questions. Compare dense, BM25, fusion and reranked modes under fixed snapshots/settings; measure recall/ranking, answer factual support, refusal quality and latency distributions. Separate cold/warm runs and account for OCR errors. The current ten-query keyword-based harness is a starting tool, not sufficient evidence for production accuracy.

## J.5 Prioritized future work — not implemented

| Priority | Proposed work | Reason / acceptance idea |
|---|---|---|
| Before external/shared exposure | Authentication, document-level authorization, tenant boundaries, strict CORS, debug-off configuration, privacy/retention review and deployment threat model | A local trusted prototype does not supply these controls. Test unauthorized access and cross-user retrieval explicitly. |
| High — answer trust | Per-claim support evaluation, stricter citation syntax/invalid-index handling and reliable refusal classification | Add adversarial cases with one valid citation plus an unsupported assertion, invalid page text, nonexistent source indices and alternate refusal wording. |
| High — correctness edges | Hard token-aware context budgeting; fix overlong-unit/overlap chunk bounds; apply intended LLM settings through the request path | Tests should enforce actual bounds and show changed configuration reaches the outbound request. |
| High — data reliability | Record model revision/dimension and chunker/config fingerprints; improve incomplete-job recovery/repair tools and backup validation | Detect semantic-incompatible same-dimension models and stale duplicate fingerprints; fault-inject every persistence transition. |
| High — document handling | Mixed native-text/image OCR coverage, confidence/reading-order review, language options and parser resource limits | Test partial text layers, complex layouts, huge page counts, damaged containers and recognition-sensitive numbers. |
| Medium — runtime efficiency | Background ingestion jobs, measured batching, more deliberate request concurrency, incremental keyword indexing, startup scalability | Benchmark CPU, memory, cold/warm latency and corpus growth before choosing optimization. No fake progress; report real job state. |
| Medium — evaluation/reproducibility | Isolate the benchmark's database, representative labels, frozen model revisions, resolved dependency lock/constraints, fresh-install CI | Run a clean-machine setup and retrieval/generation ablations. Preserve originals and never overwrite legacy evaluation data implicitly. |
| Medium — provider resilience | Explicit quota telemetry/retry guidance, safe bounded backoff, model availability preflight and tested alternative-provider configuration | Verify account/model access without enabling billing; retain clear failures rather than silent paid/model fallback. |
| Later product scope | Durable conversation state with controlled history, document-scoped questions, UI deletion with deliberate confirmation, connectors/version comparison | Implement only after access control/data lifecycle are designed. Empty package stubs are not partial implementation of these features. |

# K. Quality review and verification limits

## K.1 Pass one — completeness

Compared the report with the requested A–J scope and the Git-tracked list at 89e807b. A mechanical membership/count check found **121 source-guide rows, 121 unique paths and exact equality with all 121 tracked files**. No fixture, namespace marker, script or historical configuration was omitted. Checked chapter presence, endpoint/topic coverage and balanced code fences. The architecture diagram, source guide, safe demo, operational instructions and both interview walkthroughs are present.

## K.2 Pass two — factual accuracy

Derived the eight business method/route pairs from the actual FastAPI router decorators and confirmed every pair appears in the endpoint contract. Cross-checked the final PDF fallback and frontend source, model identifiers, selected installed versions, launch arguments, storage behavior and error mapping. Confirmed the retained log says **153 passed, one warning, 57.38 seconds, exit code 0**, and the safe live-workflow evidence records two chunks/two vectors, one Gemini request and both facts supported. Reviewed configuration wiring rather than assuming every setting is used; documented the generation-setting, context-budget, chunk-bound and provider-integration limitations.

The installed-version and current model/OCR file-size observations were obtained read-only. Fresh installation, provider billing/tier and current account-specific allowances were not established by those observations. No new full test run or live model request was made just to write this report.

## K.3 Pass three — interview clarity, contradictions and privacy

Reviewed the distinction between local retrieval and external generation; persistent manifests versus source text; a refusal versus a supported answer; and structural reference validity versus factual support. Added vocabulary before the detailed explanation and checked **20 technology-choice rows** each include a realistic alternative/trade-off. Marked the two-/five-minute scripts as suggested delivery, not timed measurements. Kept historical execution results separate from current service availability and future work separate from implemented features. Clarified PowerShell versus Command Prompt, existing environment versus fresh setup, and ordinary startup versus isolated acceptance storage.

A credential-value scan found no configured secret in the report; the private PDF filename is absent and no personal passages/answers are reproduced. Fingerprint checks of the retained protected-file manifest confirmed the environment file, original private PDF and legacy databases were unchanged. Git showed **no tracked-file diff**; the only new working-tree entry was PROJECT_TECHNICAL_REPORT.md. The branch remained codex/local-free-tier-rag and HEAD remained 89e807b. The report was not staged, committed or pushed.

## K.4 Claims deliberately left unverified

- Current account billing/tier, exact numerical free allowance and permanent future availability of the selected hosted model.
- Clean-machine installation, exact dependency/model reconstruction from mutable ranges/revisions, and a complete operating-system/Python-version matrix.
- Representative accuracy, semantic factual-support/refusal rates, p50/p95 latency, throughput, peak RAM and scale limits.
- A production security/privacy assessment, adversarial-input resilience, formal accessibility compliance or exhaustive OCR/layout accuracy.
- Complete operational support for every compatible-provider label or the retained Docker recipes.

These gaps are not filled with invented numbers or marketing claims. They are explicit limits of the available evidence and candidates for the proposed work in J.5.

This report is an explanation of an inspected commit and recorded execution results. It does not certify security, universal factual accuracy, free-tier availability, performance, or portability beyond the stated evidence. Its safe demo intentionally avoids personal content.
