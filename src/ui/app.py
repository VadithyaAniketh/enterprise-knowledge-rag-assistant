"""Atlas — a local document workspace with transparent source evidence."""

import os
from pathlib import Path
import sys

import streamlit as st

# Streamlit also works when launched using an absolute script path.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.ui.api_client import APIClient
from src.ui.presentation import answer_state, safe, source_card

st.set_page_config(page_title="Atlas · Enterprise knowledge", page_icon=":material/hub:",
                   layout="wide", initial_sidebar_state="auto")
st.html(Path(__file__).with_name("styles.css"))
API_URL = os.getenv("BACKEND_API_URL", "http://127.0.0.1:8000").rstrip("/")
api = APIClient(API_URL)
for key, default in {"messages": [], "workspace_view": "Ask workspace", "upload_receipt": None}.items():
    st.session_state.setdefault(key, default)


@st.cache_data(ttl=5, max_entries=8, show_spinner=False)
def load_workspace(base_url):
    client = APIClient(base_url)
    return client.status(), client.documents()


def refresh_workspace():
    load_workspace.clear()


def open_library():
    st.session_state.workspace_view = "Document library"


def prepare_question(question):
    # Draft only. Choosing an idea never sends a hosted-model request.
    st.session_state.question_input = question


def select_source(message_index, source_index):
    st.session_state[f"selected_source_{message_index}"] = source_index


def clear_conversation():
    st.session_state.messages = []
    for key in list(st.session_state):
        if key.startswith("selected_source_"):
            del st.session_state[key]


def render_answer(data, index):
    state, label = answer_state(data)
    st.html(f'<div class="answer-label {state}">{safe(label)}</div>')
    if state == "insufficient":
        st.warning("The documents do not provide enough information to answer this question.", icon=":material/info:")
    elif state == "unverified":
        st.warning("This answer has missing or invalid source references. Verify it against the evidence.", icon=":material/warning:")
    st.markdown(data.get("answer", ""))
    sources = data.get("sources", [])
    if sources:
        st.html('<div class="section-kicker">Inspect the evidence</div>')
        # Each citation resolves to an exact retrieved chunk, not merely a filename.
        verified_ids = {c.get("chunk_id") for c in data.get("citations", []) if c.get("is_verified")}
        with st.container(horizontal=True, gap="xsmall"):
            for source in sources:
                if source.get("chunk_id") in verified_ids:
                    loc = f" · p. {source['page_number']}" if source.get("page_number") else ""
                    st.button(f"Source {source['source_index']}{loc}", icon=":material/format_quote:",
                              key=f"cite_{index}_{source['source_index']}", on_click=select_source,
                              args=(index, source["source_index"]), help=f"Open evidence from {source['document_name']}")
        selected = st.session_state.get(f"selected_source_{index}")
        for source in sources:
            source_index = source["source_index"]
            with st.expander(f"{source_index:02d} · {source['document_name']}",
                             expanded=selected == source_index, icon=":material/article:"):
                st.html(source_card(source))
                st.caption("Reference matched to this passage." if source.get("chunk_id") in verified_ids
                           else "Retrieved passage · no verified citation to this chunk.")
        st.caption("Verified references identify the source. Compare the answer with the passage to check factual support.")
    latency = data.get("latency", {})
    duration = latency.get("total_ms")
    timing = f"{duration / 1000:.1f}s · " if isinstance(duration, (int, float)) else ""
    st.html(f'<div class="answer-footer">{safe(timing)}{safe(data.get("provider", ""))} · '
            f'{safe(data.get("model_name", ""))} · {len(sources)} retrieved passages</div>')


# Render identity and navigation before network reads.
with st.sidebar:
    st.html('<div class="brand"><div class="brand-mark">A</div><div><div class="brand-word">ATLAS</div>'
            '<div class="brand-sub">ENTERPRISE KNOWLEDGE</div></div></div>')
    st.html('<div class="side-label">Your workspace</div>')
    view = st.radio("Workspace", ["Ask workspace", "Document library"], key="workspace_view", label_visibility="collapsed")
    st.button("Add documents", icon=":material/add:", width="stretch", on_click=open_library)
    st.html('<div class="sidebar-note"><strong>Answers worth inspecting.</strong>Your documents become searchable knowledge, with the original passages always one click away.</div>')
    status_slot = st.container()
    st.button("Refresh connection", icon=":material/refresh:", width="stretch", on_click=refresh_workspace)
    with st.expander("Answer settings", icon=":material/tune:"):
        top_k = st.slider("Retrieved passages", 1, 10, 3, help="More passages add context and can increase response time.")
        st.caption("Each question is independent. Previous chat messages are not sent to the model.")
    st.caption("Local workspace · Hosted generation")

status_result, documents_result = load_workspace(API_URL)
status_info = status_result.get("data", {})
docs = documents_result.get("data", []) if documents_result["success"] else []
online = status_result["success"]
with status_slot:
    connected = online and status_info.get("qdrant_connected", False)
    st.html('<div class="side-label">Connection</div>'
            f'<div class="connection {"" if connected else "offline"}"><i class="status-dot"></i>'
            f'{"API & storage connected" if connected else "Storage unavailable" if online else "API disconnected"}</div>')
    if online:
        st.html(f'<div class="sidebar-counts"><div><b>{safe(status_info.get("total_documents_indexed", 0))}</b><span>documents</span></div>'
                f'<div><b>{safe(status_info.get("total_vectors_in_qdrant", 0))}</b><span>vectors</span></div></div>')
        if status_info.get("status") == "degraded":
            st.warning("Some stored records have no available chunks. They are not recovered documents.")
    else:
        st.caption("Start the API in Terminal 1, then refresh.")

page_name = "Ask workspace" if view == "Ask workspace" else "Document library"
provider = status_info.get("llm_provider", "Hosted model")
st.html(f'<div class="topline"><div class="breadcrumb">WORKSPACE &nbsp; / &nbsp; <b>{safe(page_name)}</b></div>'
        f'<span class="pill">{safe(provider.capitalize())} · hosted answers</span></div>')

if not online:
    st.error(status_result["error"], icon=":material/cloud_off:")

if view == "Document library":
    st.html('<div class="hero"><div class="eyebrow">Build your knowledge base</div><h1>A home for<br><span>what you know.</span></h1>'
            '<p>Add a document. We’ll extract its text, index its passages, and make it ready for questions.</p></div>')
    with st.container(key="upload_panel", gap="small"):
        st.subheader("Add a document", anchor=False)
        uploaded_file = st.file_uploader("Choose a document", type=["pdf", "docx", "txt", "md", "markdown"],
                                        max_upload_size=25, label_visibility="collapsed", disabled=not online, key="document_upload")
        st.caption("PDF, Word, text or Markdown · Up to 25 MB · Scans and outlined PDFs use local OCR.")
        if uploaded_file:
            st.button("Index document", icon=":material/upload:", type="primary", key="index_document", width="stretch", disabled=not online)
            if st.session_state.index_document:
                with st.status("Indexing document…", expanded=True) as progress:
                    st.write("The API is extracting text, creating embeddings and saving searchable passages. OCR pages can take longer.")
                    result = api.upload(uploaded_file)
                    st.session_state.upload_receipt = result
                    if result["success"]:
                        progress.update(label="Already indexed" if result["data"].get("is_duplicate") else "Document indexed", state="complete", expanded=False)
                        refresh_workspace()
                        st.rerun()
                    else:
                        progress.update(label="Document could not be indexed", state="error", expanded=False)
        receipt = st.session_state.upload_receipt
        if receipt:
            if receipt["success"]:
                data = receipt["data"]
                duplicate = data.get("is_duplicate", False)
                st.success("Already in your library. No duplicate chunks or vectors were created." if duplicate else "Indexed and ready for questions.", icon=":material/check_circle:")
                st.html(f'<div class="document-name">{safe(data["document_name"])}</div>')
                st.caption(f"{data['total_chunks']} chunks · {data['total_vectors_indexed']} vectors · {data['duration_seconds']:.2f}s")
            else:
                code = f" ({receipt['status']})" if receipt.get("status") else ""
                st.error(f"Upload failed{code}: {receipt['error']}", icon=":material/error:")
    st.html('<div class="section-kicker">Your indexed documents</div>')
    if not documents_result["success"]:
        st.error("Document list unavailable. Refresh the connection to try again.")
    elif not docs:
        st.html('<div class="empty-library"><strong>Your library starts here.</strong>Upload your first document above to make it searchable.</div>')
    else:
        search = st.text_input("Find a document", placeholder="Search filenames…", key="document_search")
        visible_docs = [doc for doc in docs if search.casefold() in doc["document_name"].casefold()]
        st.caption(f"{len(visible_docs)} of {len(docs)} documents")
        for doc in visible_docs:
            complete = doc.get("status") == "indexed" and doc.get("total_chunks", 0) > 0
            state = "Indexed" if complete else "Incomplete · not available for answers"
            st.html(f'<div class="document-row"><div class="document-name">{safe(doc["document_name"])}</div>'
                    f'<div class="document-meta">{safe(doc.get("document_type", "").upper())} · {safe(doc.get("total_chunks", 0))} chunks · '
                    f'{doc.get("file_size_bytes", 0) / 1024:.1f} KB</div><div class="document-state {"" if complete else "incomplete"}">{state}</div></div>')
        if not visible_docs:
            st.caption("No filenames match. Try a shorter search.")
    st.button("Go to ask workspace", icon=":material/arrow_forward:", on_click=lambda: st.session_state.update(workspace_view="Ask workspace"))
else:
    if not st.session_state.messages:
        st.html('<div class="hero"><div class="eyebrow">Your enterprise knowledge assistant</div><h1>Your documents.<br><span>A clearer answer.</span></h1>'
                '<p>Find the insight, skip the search. Ask in plain language and follow every answer back to its source.</p>'
                '<div class="workflow"><span><b>01</b> Add documents</span><span><b>02</b> Ask a question</span><span><b>03</b> Inspect the evidence</span></div></div>')
        if online and documents_result["success"] and not docs:
            st.info("Add your first document to get started.", icon=":material/library_add:")
            st.button("Open document library", on_click=open_library, icon=":material/arrow_forward:")
        st.html('<div class="section-kicker">A few ways to begin</div>')
        with st.container(key="starters"):
            cols = st.columns(3, gap="small")
            for col, label, icon, prompt in zip(cols,
                ["Get the key points", "Find a precise detail", "Explore a document"],
                [":material/subject:", ":material/manage_search:", ":material/travel_explore:"],
                ["Summarize the key points in the documents, with sources.", "What deadlines or requirements are explicitly stated in the documents?", "What topics are covered by the indexed documents?"]):
                col.button(label, icon=icon, width="stretch", on_click=prepare_question, args=(prompt,))
        st.caption("Choose a starting point, then edit and send. No request is sent until you submit.")
    else:
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            st.markdown("### Ask your knowledge base")
            st.button("New conversation", icon=":material/add_comment:", on_click=clear_conversation)

    for index, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"], avatar=":material/person:" if message["role"] == "user" else ":material/hub:"):
            if message.get("error"):
                st.error(message["content"], icon=":material/error:")
            elif message["role"] == "assistant":
                render_answer(message["metadata"], index)
            else:
                st.markdown(message["content"])

    st.html('<div class="trust-note">Your documents stay in local storage. Relevant passages are sent to the hosted model when you ask a question.</div>')
    question = st.chat_input("Ask something about your documents…", key="question_input", max_chars=2000,
                             disabled=not online, submit_mode="disable")
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(question)
        with st.chat_message("assistant", avatar=":material/hub:"):
            with st.spinner("Finding evidence and preparing your answer…", show_time=True):
                result = api.query(question, top_k=top_k)
            if result["success"]:
                data = result["data"]
                render_answer(data, len(st.session_state.messages))
                st.session_state.messages.append({"role": "assistant", "content": data.get("answer", ""), "metadata": data})
            else:
                code = f" ({result['status']})" if result.get("status") else ""
                error = f"Query failed{code}: {result['error']}"
                st.error(error, icon=":material/error:")
                st.session_state.messages.append({"role": "assistant", "content": error, "error": True})
