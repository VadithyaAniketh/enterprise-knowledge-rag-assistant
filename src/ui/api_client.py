"""Small, credential-free HTTP boundary for the local Streamlit frontend."""

from typing import Any

import httpx


class APIClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, timeout: float = 5, **kwargs) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.request(method, f"{self.base_url}{path}", **kwargs)
            if response.is_success:
                return {"success": True, "data": response.json()}
            try:
                message = response.json().get("error", {}).get("message")
            except (ValueError, AttributeError):
                message = None
            # Never render arbitrary HTML error pages, tracebacks or request URLs.
            message = message if isinstance(message, str) else "The API could not complete this request. Please retry."
            return {"success": False, "status": response.status_code, "error": message[:700]}
        except httpx.TimeoutException:
            return {"success": False, "error": "This request timed out. Indexing or the hosted model may still be busy. Refresh document status before retrying an upload."}
        except (httpx.HTTPError, ValueError):
            return {"success": False, "error": "Cannot reach the local API. Start FastAPI in Terminal 1, then choose Refresh connection."}

    def status(self):
        return self.request("GET", "/api/v1/status")

    def documents(self):
        return self.request("GET", "/api/v1/documents")

    def upload(self, uploaded_file):
        return self.request("POST", "/api/v1/documents/upload", timeout=240,
                            files={"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")})

    def query(self, question: str, top_k: int = 5):
        return self.request("POST", "/api/v1/query", timeout=150,
                            json={"question": question, "top_k": top_k,
                                  "max_context_chars": 4000, "relevance_threshold": None})
