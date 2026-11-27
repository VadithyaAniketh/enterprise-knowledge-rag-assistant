"""BM25 sparse keyword retrieval engine using BM25Okapi."""

import re
from typing import Any, Dict, List, Optional
from rank_bm25 import BM25Okapi

from src.core.logging import setup_logging
from src.ingestion.models import DocumentChunk, ProcessedDocument
from src.retrieval.models import ScoredChunk

logger = setup_logging()


class BM25Retriever:
    """Provides sparse lexical retrieval over document chunks using BM25Okapi."""

    _TOKEN_PATTERN = re.compile(r"\b\w+\b")

    def __init__(self) -> None:
        """Initialize BM25 index structures and chunk metadata cache."""
        self._chunks_map: Dict[str, Dict[str, Any]] = {}
        self._corpus_chunk_ids: List[str] = []
        self._tokenized_corpus: List[List[str]] = []
        self._bm25: Optional[BM25Okapi] = None

    @classmethod
    def tokenize(cls, text: str) -> List[str]:
        """Convert text into normalized lowercase tokens for BM25 indexing."""
        if not text:
            return []
        return cls._TOKEN_PATTERN.findall(text.lower())

    def index_document(self, processed_doc: ProcessedDocument) -> int:
        """Index chunks from a ProcessedDocument into the BM25 corpus."""
        return self.index_chunks(processed_doc.chunks)

    def index_chunks(self, chunks: List[DocumentChunk]) -> int:
        """Index a batch of DocumentChunks into the BM25 store and rebuild the index."""
        if not chunks:
            return 0

        for chunk in chunks:
            c_meta = chunk.metadata
            chunk_data = {
                "chunk_id": chunk.chunk_id,
                "document_id": c_meta.document_id,
                "document_name": c_meta.document_name,
                "document_type": c_meta.document_type.value if hasattr(c_meta.document_type, "value") else str(c_meta.document_type),
                "source_path": c_meta.source_path,
                "page_number": c_meta.page_number,
                "section_title": c_meta.section_title,
                "chunk_index": c_meta.chunk_index,
                "text": chunk.text,
                "char_count": c_meta.char_count,
                "word_count": c_meta.word_count,
            }
            self._chunks_map[chunk.chunk_id] = chunk_data

        self._rebuild_bm25_index()
        logger.info("BM25 index updated with %d chunks (Total in index: %d)", len(chunks), len(self._chunks_map))
        return len(chunks)

    def remove_document(self, document_id: str) -> int:
        """Remove all chunks belonging to a document from the BM25 corpus."""
        to_delete = [
            cid for cid, data in self._chunks_map.items()
            if data["document_id"] == document_id
        ]
        for cid in to_delete:
            del self._chunks_map[cid]

        if to_delete:
            self._rebuild_bm25_index()
            logger.info("Removed %d chunks for document '%s' from BM25 index", len(to_delete), document_id)
        return len(to_delete)

    def clear(self) -> None:
        """Clear all indexed documents from the BM25 corpus."""
        self._chunks_map.clear()
        self._corpus_chunk_ids.clear()
        self._tokenized_corpus.clear()
        self._bm25 = None

    def _rebuild_bm25_index(self) -> None:
        """Reconstruct the BM25Okapi index from the current chunks map."""
        if not self._chunks_map:
            self._corpus_chunk_ids = []
            self._tokenized_corpus = []
            self._bm25 = None
            return

        self._corpus_chunk_ids = list(self._chunks_map.keys())
        self._tokenized_corpus = [
            self.tokenize(self._chunks_map[cid]["text"])
            for cid in self._corpus_chunk_ids
        ]
        self._bm25 = BM25Okapi(self._tokenized_corpus)
        # In tiny corpora Okapi IDF may be zero/negative even for exact matches.
        # Keep matching terms eligible for rank fusion; nonmatches still score 0.
        self._bm25.idf = {term: max(value, 1e-6) for term, value in self._bm25.idf.items()}

    def count_chunks(self) -> int:
        """Return total chunks currently tracked in the BM25 corpus."""
        return len(self._chunks_map)

    def retrieve(
        self,
        query: str,
        limit: int = 20,
        filter_criteria: Optional[Dict[str, Any]] = None,
    ) -> List[ScoredChunk]:
        """Query the BM25 index and return top matching chunks with scores and metadata.

        Args:
            query: User search query text.
            limit: Maximum candidate chunks to return.
            filter_criteria: Optional metadata filtering constraints.

        Returns:
            List of ScoredChunk objects ranked by BM25 score.
        """
        if not query or not query.strip() or self._bm25 is None or not self._corpus_chunk_ids:
            return []

        tokenized_query = self.tokenize(query.strip())
        if not tokenized_query:
            return []

        # Get raw BM25 scores across all corpus documents
        doc_scores = self._bm25.get_scores(tokenized_query)

        # Pair scores with chunk IDs and filter by metadata
        candidate_pairs = []
        for idx, score in enumerate(doc_scores):
            if score <= 0.0:
                continue

            chunk_id = self._corpus_chunk_ids[idx]
            chunk_data = self._chunks_map[chunk_id]

            # Apply metadata filters if specified
            if filter_criteria and not self._matches_filter(chunk_data, filter_criteria):
                continue

            candidate_pairs.append((float(score), chunk_data))

        # Sort candidates descending by BM25 score
        candidate_pairs.sort(key=lambda item: item[0], reverse=True)
        top_candidates = candidate_pairs[:limit]

        # Convert to ScoredChunk instances
        scored_chunks: List[ScoredChunk] = []
        for rank_idx, (score, p) in enumerate(top_candidates, 1):
            chunk = ScoredChunk(
                chunk_id=p["chunk_id"],
                document_id=p["document_id"],
                document_name=p["document_name"],
                document_type=p["document_type"],
                source_path=p.get("source_path"),
                page_number=p.get("page_number"),
                section_title=p.get("section_title"),
                chunk_index=p.get("chunk_index", 0),
                text=p["text"],
                char_count=p.get("char_count", len(p["text"])),
                word_count=p.get("word_count", len(p["text"].split())),
                score=score,
                bm25_score=score,
                bm25_rank=rank_idx,
                final_rank=rank_idx,
                retrieval_method="bm25",
            )
            scored_chunks.append(chunk)

        return scored_chunks

    @staticmethod
    def _matches_filter(chunk_data: Dict[str, Any], filter_criteria: Dict[str, Any]) -> bool:
        """Check if chunk data satisfies filter constraints."""
        for key, val in filter_criteria.items():
            if val is not None and chunk_data.get(key) != val:
                return False
        return True
