"""Evaluation harness for comparing Dense, BM25, Hybrid RRF, and Cross-Encoder Reranking retrieval."""

import json
from pathlib import Path
import time
from typing import Any, Dict, List

from src.core.config import QdrantSettings, SQLiteSettings
from src.indexing.service import IndexingService
from src.ingestion.pipeline import IngestionPipeline
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.dense import DenseRetriever
from src.retrieval.models import RetrievalMode, RetrievalRequest
from src.retrieval.reranker import CrossEncoderReranker
from src.retrieval.service import RetrievalService
from src.storage.embeddings import EmbeddingService
from src.storage.qdrant_adapter import QdrantAdapter
from src.storage.sqlite_metadata import SQLiteMetadataStore


def is_chunk_relevant(chunk_text: str, doc_name: str, target: Dict[str, Any]) -> bool:
    """Determine if a retrieved chunk matches ground truth target document and keywords."""
    if doc_name != target["target_document"]:
        return False

    # Check if any expected keyword is present in the chunk text
    text_lower = chunk_text.lower()
    for kw in target.get("expected_keywords", []):
        if kw.lower() in text_lower:
            return True

    # Check section title if keywords not matched
    target_section = target.get("target_section", "")
    if target_section and target_section.lower() in text_lower:
        return True

    return False


def evaluate_mode(
    retrieval_service: RetrievalService,
    eval_items: List[Dict[str, Any]],
    mode: RetrievalMode,
    top_k: int = 5,
) -> Dict[str, Any]:
    """Evaluate a specific retrieval mode across all evaluation benchmark items."""
    hits_at_1 = 0
    hits_at_3 = 0
    hits_at_5 = 0
    reciprocal_ranks = []
    precision_at_1_list = []
    precision_at_3_list = []
    precision_at_5_list = []
    latencies_ms = []

    per_query_details = []

    for item in eval_items:
        query = item["query"]
        req = RetrievalRequest(query=query, top_k=top_k, candidate_k=20, mode=mode)

        t0 = time.perf_counter()
        resp = retrieval_service.retrieve(req)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)

        # Evaluate retrieved chunks
        chunks = resp.chunks
        first_relevant_rank = None
        relevant_in_top1 = 0
        relevant_in_top3 = 0
        relevant_in_top5 = 0

        for rank, chunk in enumerate(chunks, 1):
            if is_chunk_relevant(chunk.text, chunk.document_name, item):
                if first_relevant_rank is None:
                    first_relevant_rank = rank
                if rank == 1:
                    relevant_in_top1 += 1
                if rank <= 3:
                    relevant_in_top3 += 1
                if rank <= 5:
                    relevant_in_top5 += 1

        if first_relevant_rank == 1:
            hits_at_1 += 1
        if first_relevant_rank is not None and first_relevant_rank <= 3:
            hits_at_3 += 1
        if first_relevant_rank is not None and first_relevant_rank <= 5:
            hits_at_5 += 1

        rr = 1.0 / first_relevant_rank if first_relevant_rank else 0.0
        reciprocal_ranks.append(rr)

        precision_at_1_list.append(relevant_in_top1 / 1.0)
        precision_at_3_list.append(relevant_in_top3 / min(3, max(1, len(chunks))))
        precision_at_5_list.append(relevant_in_top5 / min(5, max(1, len(chunks))))

        per_query_details.append({
            "id": item["id"],
            "query": query,
            "query_type": item.get("query_type"),
            "first_rank": first_relevant_rank,
            "latency_ms": round(elapsed_ms, 2),
            "top_doc": chunks[0].document_name if chunks else "none",
        })

    n = len(eval_items)
    return {
        "mode": mode.value,
        "queries_count": n,
        "recall_at_1": round(hits_at_1 / n, 4),
        "recall_at_3": round(hits_at_3 / n, 4),
        "recall_at_5": round(hits_at_5 / n, 4),
        "mrr": round(sum(reciprocal_ranks) / n, 4),
        "precision_at_1": round(sum(precision_at_1_list) / n, 4),
        "precision_at_3": round(sum(precision_at_3_list) / n, 4),
        "precision_at_5": round(sum(precision_at_5_list) / n, 4),
        "avg_latency_ms": round(sum(latencies_ms) / n, 2),
        "details": per_query_details,
    }


def main() -> None:
    print("=" * 85)
    print("MILESTONE 5 -- QUANTITATIVE RETRIEVAL BENCHMARK & EVALUATION")
    print("=" * 85)

    # 1. Setup Indexing and Retrieval Environment
    print("[1] Initializing indexing pipeline and indexing test fixtures...")
    fixtures_dir = Path("tests/fixtures/documents")
    sample_files = [
        fixtures_dir / "employee_handbook.md",
        fixtures_dir / "remote_work_policy.txt",
        fixtures_dir / "leave_policy.docx",
        fixtures_dir / "it_security_policy.pdf",
    ]

    embedding_service = EmbeddingService()
    qdrant_adapter = QdrantAdapter(
        settings=QdrantSettings(host=":memory:", collection_name="eval_knowledge_base"),
        in_memory=True,
    )
    bm25_retriever = BM25Retriever()
    sqlite_store = SQLiteMetadataStore(
        settings=SQLiteSettings(db_path="data/eval_metadata.db")
    )
    ingestion_pipeline = IngestionPipeline(chunk_size=350, chunk_overlap=50)

    indexing_service = IndexingService(
        ingestion_pipeline=ingestion_pipeline,
        embedding_service=embedding_service,
        qdrant_adapter=qdrant_adapter,
        metadata_store=sqlite_store,
        bm25_retriever=bm25_retriever,
    )

    t_index_start = time.perf_counter()
    for f in sample_files:
        indexing_service.index_file(f, force_reindex=True)
    t_index = time.perf_counter() - t_index_start
    print(f"    Indexed {len(sample_files)} documents ({qdrant_adapter.count_vectors()} chunks) in {t_index:.4f}s")

    # 2. Setup Retrieval Service
    dense_retriever = DenseRetriever(
        embedding_service=embedding_service,
        qdrant_adapter=qdrant_adapter,
    )
    reranker = CrossEncoderReranker()
    retrieval_service = RetrievalService(
        dense_retriever=dense_retriever,
        bm25_retriever=bm25_retriever,
        reranker=reranker,
    )

    # 3. Load Golden Evaluation Dataset
    eval_dataset_path = Path("tests/fixtures/eval_dataset.json")
    with open(eval_dataset_path, "r", encoding="utf-8") as fp:
        eval_items = json.load(fp)
    print(f"[2] Loaded {len(eval_items)} golden benchmark queries from '{eval_dataset_path}'\n")

    # 4. Evaluate all 4 Retrieval Strategies
    modes = [
        (RetrievalMode.DENSE_ONLY, "Dense-Only (all-MiniLM-L6-v2)"),
        (RetrievalMode.BM25_ONLY, "BM25-Only (BM25Okapi)"),
        (RetrievalMode.RRF_ONLY, "Hybrid RRF (Dense + BM25)"),
        (RetrievalMode.HYBRID, "Hybrid + Cross-Encoder Rerank"),
    ]

    results = []
    for mode, desc in modes:
        print(f"--> Evaluating: {desc}...")
        metrics = evaluate_mode(retrieval_service, eval_items, mode=mode, top_k=5)
        results.append((desc, metrics))

    # 5. Output Summary Metrics Table
    print("\n" + "=" * 95)
    print(f"{'Retrieval Strategy':<32} | {'Recall@1':<8} | {'Recall@3':<8} | {'Recall@5':<8} | {'MRR':<8} | {'Avg Latency':<12}")
    print("-" * 95)
    for desc, m in results:
        print(f"{desc:<32} | {m['recall_at_1']:<8.2%} | {m['recall_at_3']:<8.2%} | {m['recall_at_5']:<8.2%} | {m['mrr']:<8.4f} | {m['avg_latency_ms']:<8.2f} ms")
    print("=" * 95)

    # 6. Output Query Breakdown for Hybrid + Reranking
    hybrid_metrics = results[-1][1]
    print("\n[3] Per-Query Detailed Results for Hybrid + Cross-Encoder Reranking:")
    for d in hybrid_metrics["details"]:
        rank_str = f"Rank {d['first_rank']}" if d['first_rank'] else "NOT FOUND"
        print(f"  [{d['id']}] ({d['query_type']:<7}) {d['query'][:55]:<55} -> {rank_str:<10} | Top Doc: {d['top_doc']} ({d['latency_ms']}ms)")

    print("\n" + "=" * 85)
    print("EVALUATION BENCHMARK COMPLETE")
    print("=" * 85)


if __name__ == "__main__":
    main()
