"""Streamlit user interface for the Enterprise Knowledge RAG Assistant."""

import os
from typing import Any, Dict, List, Optional
import httpx
import streamlit as st

# Application Configuration
BACKEND_API_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(
    page_title="Enterprise Knowledge RAG Assistant",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom Corporate CSS
st.markdown(
    """
    <style>
    .main-title {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    .sub-title {
        font-size: 1.05rem;
        color: #64748B;
        margin-bottom: 1.5rem;
    }
    .evidence-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 12px 16px;
        margin-bottom: 10px;
        font-size: 0.9rem;
    }
    .citation-badge {
        display: inline-block;
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #BFDBFE;
        border-radius: 4px;
        padding: 2px 8px;
        font-size: 0.82rem;
        font-weight: 500;
        margin-right: 6px;
        margin-bottom: 4px;
    }
    .metric-badge {
        font-size: 0.8rem;
        color: #475569;
        background-color: #F1F5F9;
        padding: 3px 8px;
        border-radius: 4px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def fetch_backend_status() -> Optional[Dict[str, Any]]:
    """Query backend status API endpoint."""
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.get(f"{BACKEND_API_URL}/api/v1/status")
            if resp.status_code == 200:
                return resp.json()
    except Exception:
        pass
    return None


def fetch_documents_list() -> List[Dict[str, Any]]:
    """Retrieve list of indexed documents from backend."""
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.get(f"{BACKEND_API_URL}/api/v1/documents")
            if resp.status_code == 200:
                return resp.json()
    except Exception:
        pass
    return []


def upload_document_to_backend(uploaded_file) -> Dict[str, Any]:
    """Upload and index a document through the backend REST API."""
    files = {
        "file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")
    }
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(f"{BACKEND_API_URL}/api/v1/documents/upload", files=files)
        if resp.status_code in (200, 201):
            return {"success": True, "data": resp.json()}
        else:
            try:
                err_data = resp.json().get("error", {})
                msg = err_data.get("message", resp.text)
            except Exception:
                msg = resp.text
            return {"success": False, "error": f"Upload failed ({resp.status_code}): {msg}"}


def submit_query_to_backend(question: str, top_k: int = 5) -> Dict[str, Any]:
    """Send natural language query to backend API."""
    payload = {
        "question": question,
        "top_k": top_k,
        "max_context_chars": 4000,
        "relevance_threshold": None,
    }
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(f"{BACKEND_API_URL}/api/v1/query", json=payload)
            if resp.status_code == 200:
                return {"success": True, "data": resp.json()}
            else:
                try:
                    err_data = resp.json().get("error", {})
                    msg = err_data.get("message", resp.text)
                except Exception:
                    msg = resp.text
                return {"success": False, "error": f"Query failed ({resp.status_code}): {msg}"}
    except httpx.TimeoutException:
        return {
            "success": False,
            "error": "Query request timed out. The API or hosted model is taking longer than expected. Please retry.",
        }
    except Exception as e:
        return {"success": False, "error": f"Connection error: {e}"}


# ==============================================================================
# Sidebar: System Health, Document Upload & Knowledge Base
# ==============================================================================
with st.sidebar:
    st.image("https://img.icons8.com/color/96/knowledge-sharing.png", width=64)
    st.markdown("### 🏢 Knowledge Base")

    # 1. Operational Status Indicator
    status_info = fetch_backend_status()
    if status_info:
        qdrant_ok = status_info.get("qdrant_connected", False)
        st.success(f"🟢 API Online (v{status_info.get('api_version', '0.1.0')})")
        if qdrant_ok:
            st.markdown(f"**Vector storage:** 🟢 {status_info.get('storage_mode', 'unknown')}")
        else:
            st.markdown("**Vector storage:** 🔴 Unavailable")
        if status_info.get("status") == "degraded":
            st.warning("Knowledge-base storage is incomplete or unavailable. Check API status and logs.")

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Documents", status_info.get("total_documents_indexed", 0))
        with col2:
            st.metric("Vectors", status_info.get("total_vectors_in_qdrant", 0))
    else:
        st.error("🔴 Backend API Disconnected")
        st.caption(f"Cannot reach `{BACKEND_API_URL}`. Ensure FastAPI backend is running.")

    st.markdown("---")

    # 2. Document Upload Section
    st.markdown("#### 📤 Upload & Index Document")
    uploaded_file = st.file_uploader(
        "Select policy document",
        type=["pdf", "docx", "txt", "md"],
        help="Supported formats: PDF, Microsoft Word (.docx), Plain Text (.txt), Markdown (.md)",
    )

    if uploaded_file is not None:
        if st.button("🚀 Upload & Index Document", width="stretch", type="primary"):
            with st.spinner(f"Ingesting & indexing '{uploaded_file.name}'..."):
                res = upload_document_to_backend(uploaded_file)
                if res["success"]:
                    data = res["data"]
                    st.success(
                        f"✅ **{data['document_name']}** indexed successfully!\n"
                        f"- Chunks: {data['total_chunks']} | Vectors: {data['total_vectors_indexed']}\n"
                        f"- Time: {data['duration_seconds']:.2f}s"
                    )
                    st.rerun()
                else:
                    st.error(res["error"])

    st.markdown("---")

    # 3. Indexed Documents Manifest
    st.markdown("#### 📚 Indexed Repository")
    docs_list = fetch_documents_list()
    if docs_list:
        with st.expander(f"Tracked Documents ({len(docs_list)})", expanded=False):
            for doc in docs_list:
                status_icon = "🟢" if doc.get("status") == "indexed" else "🔴"
                st.markdown(
                    f"**{status_icon} {doc['document_name']}**  \n"
                    f"`{doc['document_type'].upper()}` | {doc.get('total_chunks', 0)} chunks | {doc.get('file_size_bytes', 0):,} bytes"
                )
                st.divider()
    else:
        st.caption("No documents currently indexed. Upload files above to populate.")


# ==============================================================================
# Main Interface: Chat, Grounded Answers & Source Verification
# ==============================================================================

st.markdown('<div class="main-title">Enterprise Knowledge RAG Assistant</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Document-based answers with traceable citations and source evidence to inspect.</div>',
    unsafe_allow_html=True,
)
st.caption("Source references link to retrieved text. Inspect the evidence to confirm factual support.")

# Initialize Chat History in Session State
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display Conversation History
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        # If assistant response has metadata, render source citations and evidence
        if msg["role"] == "assistant" and "metadata" in msg:
            meta = msg["metadata"]
            if meta.get("has_sufficient_context", True) and not meta.get("is_grounded", False):
                st.warning("This answer has missing or invalid source references. Verify it against the evidence.")

            # 1. Show Verified Citation Badges
            citations = meta.get("citations", [])
            if citations:
                st.markdown("**Source Citations:**")
                badges_html = "".join([
                    f'<span class="citation-badge">📌 {c["document_name"]}' +
                    (f' (p. {c["page_number"]})' if c.get("page_number") else '') +
                    (f' — {c["section_title"]}' if c.get("section_title") else '') +
                    f'</span>'
                    for c in citations if c.get("is_verified", True)
                ])
                st.markdown(badges_html, unsafe_allow_html=True)

            # 2. Expandable Supporting Evidence Block
            sources = meta.get("sources", [])
            if sources:
                with st.expander(f"🔍 View Supporting Evidence ({len(sources)} source chunks)", expanded=False):
                    for src in sources:
                        page_str = f"Page {src['page_number']}" if src.get("page_number") else "Full Document"
                        sec_str = f" | Section: {src['section_title']}" if src.get("section_title") else ""
                        score_val = src.get("score", 0.0)

                        st.markdown(
                            f"""
                            <div class="evidence-card">
                                <strong>[SOURCE {src['source_index']}] {src['document_name']}</strong> ({page_str}{sec_str})<br>
                                <span style="font-size: 0.8rem; color: #64748B;">Relevance Score: {score_val:.4f} | Chunk ID: <code>{src['chunk_id'][:12]}...</code></span>
                                <hr style="margin: 6px 0;">
                                <p style="margin-bottom: 0; white-space: pre-wrap;">{src['text']}</p>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

            # 3. Latency & Grounding Footer
            lat = meta.get("latency", {})
            st.markdown(
                f'<span class="metric-badge">⚡ Latency: {lat.get("total_ms", 0):.0f}ms (Retrieval: {lat.get("retrieval_ms", 0):.0f}ms, Gen: {lat.get("generation_ms", 0):.0f}ms) | Model: {meta.get("model_name", "N/A")}</span>',
                unsafe_allow_html=True,
            )

# User Query Input
user_query = st.chat_input("Ask a question about enterprise policies, security, benefits, or guidelines...")

if user_query:
    # Append and render user query
    st.session_state.messages.append({"role": "user", "content": user_query})
    with st.chat_message("user"):
        st.markdown(user_query)

    # Execute RAG query against FastAPI backend
    with st.chat_message("assistant"):
        with st.spinner("Retrieving knowledge and synthesizing grounded answer..."):
            query_res = submit_query_to_backend(user_query)

            if query_res["success"]:
                data = query_res["data"]
                answer_text = data.get("answer", "")
                has_sufficient = data.get("has_sufficient_context", True)

                # Render warning if context is insufficient
                if not has_sufficient:
                    st.warning("⚠️ **Notice:** The knowledge base does not contain sufficient evidence to fully answer this question.")

                if has_sufficient and not data.get("is_grounded", False):
                    st.warning("This answer has missing or invalid source references. Verify it against the evidence.")
                st.markdown(answer_text)

                # Render Citation Badges
                citations = data.get("citations", [])
                if citations:
                    st.markdown("**Source Citations:**")
                    badges_html = "".join([
                        f'<span class="citation-badge">📌 {c["document_name"]}' +
                        (f' (p. {c["page_number"]})' if c.get("page_number") else '') +
                        (f' — {c["section_title"]}' if c.get("section_title") else '') +
                        f'</span>'
                        for c in citations if c.get("is_verified", True)
                    ])
                    st.markdown(badges_html, unsafe_allow_html=True)

                # Render Supporting Evidence
                sources = data.get("sources", [])
                if sources:
                    with st.expander(f"🔍 View Supporting Evidence ({len(sources)} source chunks)", expanded=False):
                        for src in sources:
                            page_str = f"Page {src['page_number']}" if src.get("page_number") else "Full Document"
                            sec_str = f" | Section: {src['section_title']}" if src.get("section_title") else ""
                            score_val = src.get("score", 0.0)

                            st.markdown(
                                f"""
                                <div class="evidence-card">
                                    <strong>[SOURCE {src['source_index']}] {src['document_name']}</strong> ({page_str}{sec_str})<br>
                                    <span style="font-size: 0.8rem; color: #64748B;">Relevance Score: {score_val:.4f} | Chunk ID: <code>{src['chunk_id'][:12]}...</code></span>
                                    <hr style="margin: 6px 0;">
                                    <p style="margin-bottom: 0; white-space: pre-wrap;">{src['text']}</p>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )

                # Latency & Model Footer
                lat = data.get("latency", {})
                st.markdown(
                    f'<span class="metric-badge">⚡ Latency: {lat.get("total_ms", 0):.0f}ms (Retrieval: {lat.get("retrieval_ms", 0):.0f}ms, Gen: {lat.get("generation_ms", 0):.0f}ms) | Model: {data.get("model_name", "N/A")}</span>',
                    unsafe_allow_html=True,
                )

                # Save assistant response to session state
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer_text,
                    "metadata": data,
                })
            else:
                error_msg = f"❌ **Error:** {query_res['error']}"
                st.error(error_msg)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": error_msg,
                })
