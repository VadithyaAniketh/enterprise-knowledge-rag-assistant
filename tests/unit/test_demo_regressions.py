"""Regressions found while demonstrating a small local knowledge base."""

from types import SimpleNamespace

import pytest

from src.generation.citations import CitationExtractor, CitationVerifier
from src.generation.models import Citation, ContextBlock
from src.generation.service import GenerationService, INSUFFICIENT_CONTEXT_MESSAGE
from src.ingestion.models import DocumentChunk, ChunkMetadata
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.models import ScoredChunk


@pytest.mark.parametrize("size", [1, 2])
def test_bm25_finds_matching_terms_in_a_tiny_corpus(size):
    texts = ["Submit receipts within 7 days.", "Water the garden on Wednesday."][:size]
    chunks = [DocumentChunk(
        chunk_id=str(i), chunk_index=i, text=text,
        metadata=ChunkMetadata(document_id="d", document_name="sample.md", document_type="md",
                               chunk_id=str(i), chunk_index=i, char_count=len(text), word_count=len(text.split())),
    ) for i, text in enumerate(texts)]
    retriever = BM25Retriever()
    retriever.index_chunks(chunks)
    assert retriever.retrieve("receipts")[0].chunk_id == "0"
    assert retriever.retrieve("absentword") == []


@pytest.mark.parametrize("name,page,section", [
    ("policy.pdf", 99, "Travel"), ("policy.pdf", 1, "Nonexistent"),
    ("policy", 1, "Travel"),
])
def test_citations_do_not_verify_a_wrong_page_section_or_partial_filename(name, page, section):
    block = ContextBlock(source_index=1, chunk_id="c", document_id="d", document_name="policy.pdf",
                         document_type="pdf", page_number=1, section_title="Travel", text="Travel cap: INR 1250.")
    citation = Citation(document_name=name, page_number=page, section_title=section, raw_citation="[test]")
    assert not CitationVerifier.verify_citations([citation], [block])[0].is_verified


@pytest.mark.parametrize("answer,grounded", [("An unsupported assertion with no citation.", False), (INSUFFICIENT_CONTEXT_MESSAGE, True)])
def test_uncited_substantive_answers_are_not_labelled_grounded(answer, grounded):
    chunk = ScoredChunk(chunk_id="c", document_id="d", document_name="sample.txt", document_type="txt", text="The sky is blue.")
    service = GenerationService(
        retrieval_service=SimpleNamespace(retrieve=lambda req: SimpleNamespace(chunks=[chunk])),
        llm_provider=SimpleNamespace(generate=lambda **kw: answer, model_name="mock", provider_name="mock"),
    )
    assert service.generate("What color is the sky?").is_grounded is grounded


def test_source_index_keeps_its_exact_chunk_when_document_labels_are_identical():
    blocks = [ContextBlock(source_index=i, chunk_id=str(i), document_id="d", document_name="sample.md",
                           document_type="md", section_title="Policy", text=text)
              for i, text in [(1, "Travel cap."), (2, "Office watering schedule.")]]
    citations = CitationExtractor.extract_citations("Water on Wednesday [SOURCE 2].", blocks)
    checked = CitationVerifier.verify_citations(citations, blocks)
    assert checked[0].is_verified and checked[0].chunk_id == "2"
