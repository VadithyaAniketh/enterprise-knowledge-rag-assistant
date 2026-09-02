"""Unit tests for CitationExtractor and CitationVerifier."""

from src.generation.citations import CitationExtractor, CitationVerifier
from src.generation.models import ContextBlock


def test_citation_extractor_standard_and_section_formats() -> None:
    """Verify parsing multiple standard citation formats from LLM response text."""
    text = (
        "Staff receive 20 days PTO [doc:leave_policy.docx, section:1. Annual Paid Time Off (PTO)]. "
        "Workstations lock after 5 mins [doc:it_security_policy.pdf, page:1, section:Section 2]. "
        "Stipend is $500 [doc:remote_work_policy.txt]."
    )

    citations = CitationExtractor.extract_citations(text)
    assert len(citations) == 3

    assert citations[0].document_name == "leave_policy.docx"
    assert citations[0].section_title == "1. Annual Paid Time Off (PTO)"
    assert citations[0].page_number is None

    assert citations[1].document_name == "it_security_policy.pdf"
    assert citations[1].page_number == 1
    assert citations[1].section_title == "Section 2"

    assert citations[2].document_name == "remote_work_policy.txt"
    assert citations[2].page_number is None
    assert citations[2].section_title is None


def test_citation_verifier_valid_sources() -> None:
    """Verify validating citations matching retrieved context blocks."""
    blocks = [
        ContextBlock(
            source_index=1,
            chunk_id="chunk_leave_01",
            document_id="doc_leave",
            document_name="leave_policy.docx",
            document_type="docx",
            section_title="1. Annual Paid Time Off (PTO)",
            text="Employees accrue 20 PTO days.",
            retrieval_score=0.9,
        ),
        ContextBlock(
            source_index=2,
            chunk_id="chunk_sec_01",
            document_id="doc_sec",
            document_name="it_security_policy.pdf",
            document_type="pdf",
            page_number=1,
            section_title="Section 2",
            text="Workstations lock after 5 mins.",
            retrieval_score=0.8,
        ),
    ]

    raw_text = (
        "Employees get 20 days PTO [doc:leave_policy.docx, section:1. Annual Paid Time Off (PTO)]. "
        "Workstations lock after 5 mins [doc:it_security_policy.pdf, page:1, section:Section 2]."
    )

    extracted = CitationExtractor.extract_citations(raw_text)
    verified = CitationVerifier.verify_citations(extracted, blocks)

    assert len(verified) == 2
    assert all(c.is_verified for c in verified)
    assert verified[0].chunk_id == "chunk_leave_01"
    assert verified[1].chunk_id == "chunk_sec_01"


def test_citation_verifier_detects_hallucinated_document() -> None:
    """Verify detecting and rejecting citation to a nonexistent document."""
    blocks = [
        ContextBlock(
            source_index=1,
            chunk_id="chunk_leave_01",
            document_id="doc_leave",
            document_name="leave_policy.docx",
            document_type="docx",
            text="Employees accrue 20 PTO days.",
            retrieval_score=0.9,
        )
    ]

    raw_text = (
        "The employee stock purchase plan offers a 15% discount [doc:stock_trading_policy.pdf, page:3]."
    )

    extracted = CitationExtractor.extract_citations(raw_text)
    verified = CitationVerifier.verify_citations(extracted, blocks)

    assert len(verified) == 1
    assert verified[0].is_verified is False
    assert "does not match any retrieved source" in verified[0].verification_reason
