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

## Windows / VS Code demo guide (Atlas workspace)

Open **File > Open Folder > D:\EnterpriseKnowledgeRAG** in VS Code, then create
two PowerShell terminals with **Terminal > New Terminal**. The existing `.venv`
and local `.env` are ready; do not recreate them or copy over `.env`.

Terminal 1 — API (one worker; no Docker or Ollama):

```powershell
Set-Location -LiteralPath D:\EnterpriseKnowledgeRAG
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
.\.venv\Scripts\python.exe -B -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --workers 1
```

Terminal 2 — Atlas Streamlit interface:

```powershell
Set-Location -LiteralPath D:\EnterpriseKnowledgeRAG
$env:BACKEND_API_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -B -m streamlit run src/ui/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Open [the UI](http://127.0.0.1:8501) and [API documentation](http://127.0.0.1:8000/docs).
The sidebar should show API & storage connected, and document/vector counts.
The first indexing or retrieval request can take longer while cached CPU models
load; subsequent requests reuse them.

1. Choose **Add documents** to open **Document library**, select
   `examples/moonbeam_demo_policy.md`, then choose **Index document**. This is
   fictional, non-confidential demo content. The receipt reports actual chunks,
   vectors, duration and duplicate status. Use **Go to ask workspace** afterward.
2. Ask: **What is the Moonbeam daily travel reimbursement cap, and when must
   receipts be submitted?** Expect **INR 1,250 per day** and **within 7 calendar
   days after returning from a trip**, with a citation to the sample document.
   Click a **Source** button to open its exact passage, then check both facts.
   A matched citation is not an independent factual-support verdict.
3. Ask: **How many days of paid parental leave does Moonbeam offer?** The sample
   does not state this. Expect an explicit insufficient-information response.
   Each answered question may consume a free-tier Gemini request; avoid repeated
   submissions while a request is running.
4. Re-uploading the same file must not increase the vector count. Press Ctrl+C in
   Terminal 1, then rerun its API command. The sample must still be listed and
   the status endpoint must show restored BM25 chunks and persistent vectors.
5. The current UI does not provide a delete button. Use the API's
   `DELETE /api/v1/documents/{document_id}` operation in `/docs` to delete only a
   disposable sample you intentionally uploaded, never legacy or other data.

Stop each process with **Ctrl+C in its own terminal**. To restart, rerun its
command. Do not run multiple API workers against the same embedded directory.

If Gemini is unavailable, the UI shows a sanitized error with retry/connectivity
advice. An API-disconnected sidebar means the local API is stopped; a provider
error means the API responded but hosted generation failed. No billing changes
are needed to handle quota exhaustion: wait for the project's quota reset.

Verification used these commands from PowerShell through the execution tool,
with the project open in VS Code. Running the commands in VS Code's integrated
terminals remains a manual user check, as requested. Stage 2D preserved the old
layout; Stage 2E replaced its presentation with the Atlas workspace below.

Stage 2D verification on November 27, 2026 used **two live Gemini requests**:
its travel answer matched both the INR 1,250 daily cap and the 7-calendar-day
receipt deadline in the displayed source text; the parental-leave question
received an explicit insufficient-information response. API restart retained one
sample document, two vectors and two BM25 chunks. Dense and BM25 searches both
returned the persisted sample. Duplicate upload did not increase counts; deletion
was tested only on a newly created disposable sample. A simulated provider outage
showed a useful HTTP 503 message in the actual UI without calling Gemini.

The final offline suite passed **130 tests**, with one existing Starlette/httpx
deprecation warning. Small-corpus BM25 matches and citation page/section checks
were corrected, and uncited substantive answers no longer receive a grounded
flag. These reference checks do not establish semantic factual support by
themselves. Verification servers were stopped afterward so the terminal commands
above can start cleanly; the main sample remains indexed. No key, legacy database,
backup, billing setting or GitHub remote was changed.

### Atlas frontend (Stage 2E)

The frontend retains Streamlit and FastAPI, tested with the existing Streamlit
1.62.0 installation (now the declared minimum). There is no Node build, extra runtime,
UI package, remote image, custom font download or animation library. Its visual
system uses cool paper backgrounds, a mineral-ink sidebar and amethyst accents,
with local CSS transitions and 220ms entrance animations. Reduced-motion system
preferences disable those effects. Native controls retain keyboard interaction,
with visible focus indicators; navigation collapses on narrow screens.

**Ask workspace** has editable starter drafts (no API call until submission), a
chat composer, answer status, citation buttons and expandable source passages.
Insufficient evidence and missing references have distinct notices. A verified
reference is not labelled proof of factual support. Each query is independent;
chat history is retained in the browser session, not passed as model memory.
**New conversation** clears this session's messages, not indexed documents.

**Document library** supports upload, pending-request status, persistent receipts,
filename search, document/chunk counts and explicit incomplete-record labels.
The synchronous API does not expose step percentages, so indexing has an
indeterminate running indicator rather than fabricated progress. Metadata reads
use a bounded five-second cache; **Refresh connection** and successful uploads
invalidate it. Request failures remain visible and never become fake results.
Uploaded filenames, sections and evidence text are HTML-escaped before styled
rendering. There is no API key in the frontend; `.env` remains backend-local.

Run both terminals from the repository root so Streamlit loads
`.streamlit/config.toml`. Stop an existing instance before using the same port.
The same launch commands above work for the redesigned application. The current
browser session can be refreshed to load CSS and source changes.

Stage 2E validation: 153 offline tests passed, including 11 new workspace tests;
13 focused UI tests passed again after the final presentation adjustments. One
existing Starlette/httpx deprecation warning remains. Browser checks covered
1105px desktop, 820px laptop and 390px narrow widths, keyboard focus on evidence
controls, and opening the exact cited passage. One live Gemini question used the
user-authorized existing document; its factual answer matched the retrieved
page-1 text. Re-upload correctly returned a duplicate receipt, retaining 10 chunks
and 10 vectors rather than rewriting existing data. No personal passages are
included in committed fixtures or screenshots. Stage 2E installs/downloads: zero;
frontend source and theme files total approximately 26 KiB. Local screenshots
and validation artifacts stay in the gitignored `data/stage2e-validation/` folder.

---

## 💻 API Endpoints Overview

PDF uploads first use pypdf text extraction, then PyMuPDF if needed. Pages with
visible content but no extractable text (scans or outlined letters) use **local
Tesseract OCR**. Page numbers remain attached to chunks for citations. Blank pages
are skipped; unreadable, locked or failed OCR documents return an actionable HTTP
422 response before indexing. OCR is approximate: check source evidence for names,
numbers and symbols. No external OCR service receives the PDF.

Install Python dependencies from `requirements.txt` (includes PyMuPDF core,
`>=1.28.2,<2`; no layout/ONNX package is needed). OCR additionally needs the
[Tesseract Windows engine](https://github.com/tesseract-ocr/tessdoc/blob/main/Installation.md)
and language data. Detection checks `TESSERACT_CMD`, PATH, the configured application
data directory's `tools/tesseract/tesseract.exe`, and the standard Windows install.
This PC has a portable engine at
`D:\EnterpriseKnowledgeRAGData\tools\tesseract\tesseract.exe`, with English
`tessdata/eng.traineddata`; no system-wide installation or PATH change is required.
For another location, set `TESSERACT_CMD` locally in `.env` and restart the API.
Optional settings: `PDF_OCR_ENABLED=true`, `PDF_OCR_LANGUAGE=eng`,
`PDF_OCR_DPI=300`, `PDF_OCR_TIMEOUT_SECONDS=60`. Raster input and OCR output pass
through memory, with a 25-million-pixel page limit and a per-page timeout.
On this PC PyMuPDF occupies about 53 MiB, the portable OCR engine plus English
data about 101 MiB, and its retained installer cache about 25 MiB. No ML embedding
or reranker models need to be downloaded again for OCR.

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
# Run the complete suite with isolated temporary storage and no network or live key
.venv/Scripts/python.exe -B scripts/run_offline_tests.py

# Optional coverage (Windows PowerShell, from the repository root)
.venv/Scripts/python.exe -B scripts/run_offline_tests.py --cov=src --cov-report=term-missing
```

The tracked runner replaces the older per-stage validation helpers. It redirects
Qdrant and SQLite into `data/test-runs/`, clears the live key in the test process,
uses cached models offline, and blocks network requests and access/writes to the
active databases, `.env`, backups, virtual environment and model cache. Test
workspaces are retained for inspection after failures and may be removed once
confirmed disposable; they are not part of the application's persistent data.

The project cleanup audit is retained under the gitignored `data/cleanup-audit/`
directory: a compressed complete inventory, per-file deletion manifests with
sizes/reasons/regeneration status, deletion receipts, and final verification.
The working `.venv`, `.env`, downloaded models, active external databases, legacy
databases, backups and Stage 2E screenshots are deliberately preserved. Historical
scripts and optional Docker deployment files remain for reference; Docker and
Ollama are not required by the local launch commands above.

---

## Optional historical Docker/server deployment (not used by the local demo)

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
