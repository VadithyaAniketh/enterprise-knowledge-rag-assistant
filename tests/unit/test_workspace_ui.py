"""Offline product behavior checks with explicitly synthetic API responses."""

from copy import deepcopy
from io import BytesIO

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from src.core.config import PROJECT_ROOT
from src.ui.api_client import APIClient
from src.ui.presentation import answer_state, source_card


ANSWER = {"answer": "Training lasts twelve days [SOURCE 1].", "is_grounded": True,
          "has_sufficient_context": True, "model_name": "offline-test", "provider": "mock",
          "latency": {"total_ms": 123},
          "citations": [{"is_verified": True, "chunk_id": "a"}],
          "sources": [{"source_index": 1, "chunk_id": "a", "document_name": "synthetic.pdf",
                       "page_number": 2, "text": "Training lasts twelve days."},
                      {"source_index": 2, "chunk_id": "b", "document_name": "synthetic.pdf",
                       "page_number": 3, "text": "A different passage."}]}


@pytest.fixture
def workspace(monkeypatch):
    st.cache_data.clear()
    original = httpx.Client
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path.endswith("/status"):
            return httpx.Response(200, json={"status": "healthy", "qdrant_connected": True, "llm_provider": "mock"})
        if request.url.path.endswith("/documents"):
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=ANSWER)

    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(respond), **kw))
    app = AppTest.from_file(str(PROJECT_ROOT / "src/ui/app.py"), default_timeout=15).run()
    assert not app.exception
    yield app, requests
    st.cache_data.clear()


def test_starter_prepares_draft_without_live_query(workspace):
    app, requests = workspace
    next(b for b in app.button if b.label == "Get the key points").click().run()
    assert not app.exception
    assert not any(r.url.path.endswith("/query") for r in requests)
    assert "Summarize" in app.chat_input[0].value


def test_citation_opens_exact_source_and_keeps_answer(workspace):
    app, _ = workspace
    app.chat_input[0].set_value("How long is training?").run()
    assert not app.exception
    app.button(key="cite_1_1").click().run()
    assert not app.exception
    assert app.session_state["selected_source_1"] == 1
    assert app.session_state["messages"][1]["metadata"]["sources"][0]["page_number"] == 2
    assert any("Source references verified" in item.proto.body for item in app.get("html"))


def test_library_navigation_and_persistent_duplicate_receipt(workspace):
    app, _ = workspace
    app.radio[0].set_value("Document library").run()
    app.session_state["upload_receipt"] = {"success": True, "data": {
        "document_name": "synthetic-long-" * 12 + ".pdf", "total_chunks": 4,
        "total_vectors_indexed": 4, "duration_seconds": .1, "is_duplicate": True}}
    app.run()
    assert not app.exception
    assert any("No duplicate" in item.value for item in app.success)
    app.radio[0].set_value("Ask workspace").run()
    app.radio[0].set_value("Document library").run()
    assert any("Already in your library" in item.value for item in app.success)


def test_insufficient_response_stays_distinct_after_rerun(workspace):
    app, _ = workspace
    answer = deepcopy(ANSWER)
    answer.update(has_sufficient_context=False, answer="The documents do not say.")
    app.session_state["messages"] = [{"role": "assistant", "metadata": answer}]
    app.run()
    app.run()
    assert not app.exception
    assert any("do not provide enough information" in warning.value for warning in app.warning)


def test_source_text_and_section_are_html_escaped():
    html = source_card({"text": '<script>alert("x")</script>', "section_title": '<img src=x onerror="x">'})
    assert "<script>" not in html and "<img" not in html
    assert "&lt;script&gt;" in html


def test_reference_badge_requires_verified_citations():
    assert answer_state({"is_grounded": True, "citations": []})[0] == "unverified"
    assert answer_state({"has_sufficient_context": False})[0] == "insufficient"


@pytest.mark.parametrize("kind", ["html", "timeout", "connect", "quota"])
def test_api_errors_are_useful_without_raw_details(monkeypatch, kind):
    original = httpx.Client
    def respond(request):
        if kind == "timeout":
            raise httpx.ReadTimeout("private internal diagnostics")
        if kind == "connect":
            raise httpx.ConnectError("private internal diagnostics")
        if kind == "quota":
            return httpx.Response(429, json={"error": {"message": "Free-tier quota exhausted. Retry later."}})
        return httpx.Response(502, text="<html>private internal diagnostics</html>")
    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(respond), **kw))
    result = APIClient("http://local.test").query("synthetic question")
    assert not result["success"]
    assert "private internal" not in result["error"]
    if kind == "quota":
        assert "quota exhausted" in result["error"]


def test_upload_uses_actual_multipart_bytes(monkeypatch):
    original = httpx.Client
    def respond(request):
        assert b"synthetic content" in request.content
        assert "multipart/form-data" in request.headers["content-type"]
        return httpx.Response(201, json={"total_chunks": 1})
    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(respond), **kw))
    file = BytesIO(b"synthetic content")
    file.name, file.type = "synthetic.txt", "text/plain"
    assert APIClient("http://local.test").upload(file)["data"]["total_chunks"] == 1
