"""Escaped presentation fragments; no document text is treated as HTML."""

from html import escape


def safe(value) -> str:
    return escape(str(value), quote=True)


def source_card(source: dict) -> str:
    location = f"Page {source['page_number']}" if source.get("page_number") else "Document passage"
    section = f" · {safe(source['section_title'])}" if source.get("section_title") else ""
    return (
        f'<article class="source-card"><div class="source-location">{safe(location)}{section}</div>'
        f'<div class="source-passage">{safe(source.get("text", ""))}</div></article>'
    )


def answer_state(data: dict) -> tuple[str, str]:
    """Citation validity is reference validation, never a factual guarantee."""
    if not data.get("has_sufficient_context", True):
        return "insufficient", "Insufficient information"
    if data.get("is_grounded") and data.get("citations") and all(c.get("is_verified", False) for c in data["citations"]):
        return "referenced", "Source references verified"
    return "unverified", "Check source support"
