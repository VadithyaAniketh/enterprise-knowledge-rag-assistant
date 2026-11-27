"""Exercise the existing Streamlit error and reference-warning paths offline."""

import httpx
import pytest
from streamlit.testing.v1 import AppTest
from src.core.config import PROJECT_ROOT


@pytest.mark.parametrize("status", [200, 503])
def test_ui_shows_missing_references_or_provider_outage(monkeypatch, status):
    original = httpx.Client
    def respond(request):
        if request.url.path == "/api/v1/status":
            return httpx.Response(200, json={"status": "healthy", "qdrant_connected": True, "storage_mode": "local"})
        if request.url.path == "/api/v1/documents":
            return httpx.Response(200, json=[])
        if status == 503:
            return httpx.Response(503, json={"error": {"message": "Cannot reach the hosted model. Check your internet connection."}})
        return httpx.Response(200, json={
            "answer": "An uncited answer.", "has_sufficient_context": True, "is_grounded": False,
            "citations": [], "sources": [], "latency": {}, "model_name": "offline-test",
        })
    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(respond), **kw))
    app = AppTest.from_file(str(PROJECT_ROOT / "src/ui/app.py"), default_timeout=15).run()
    assert not app.exception
    app.chat_input[0].set_value("What does the sample say?").run()
    assert not app.exception
    if status == 503:
        assert any("Query failed (503)" in error.value and "internet connection" in error.value for error in app.error)
    else:
        assert any("missing or invalid source references" in warning.value for warning in app.warning)
