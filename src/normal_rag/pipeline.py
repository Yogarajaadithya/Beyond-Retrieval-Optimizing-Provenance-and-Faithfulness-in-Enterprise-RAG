"""
pipeline.py

Normal RAG full pipeline — single entry point that wires together:
    1. Dense retrieval    (Qdrant vector search)
    2. Sparse retrieval   (BM25 keyword search)
    3. RRF fusion         (Reciprocal Rank Fusion)
    4. Neural reranker    (cross-encoder final ranking)

Usage:
    pipeline = NormalRAGPipeline()
    results = pipeline.retrieve("What is the leave policy for faculty?", top_k=5)
"""

import time
from dataclasses import dataclass, field

from src.embedding.embedder import Embedder
from src.storage.vector_store import VectorStore
from src.normal_rag.sparse_retriever import SparseRetriever
from src.normal_rag.rank_fusion import RRFusion
from src.normal_rag.reranker import Reranker


# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------

@dataclass
class RetrievedSource:
    """A single retrieved source with full provenance and scores."""
    chunk_id: str
    doc_name: str
    page_number: int
    section: str
    section_level: int
    text: str
    char_start: int
    char_end: int
    # Scores (populated depending on which stages ran)
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0
    title_boost: float = 0.0
    final_score: float = 0.0
    source_ranks: list[int] = field(default_factory=list)


@dataclass
class NormalRAGResult:
    """Full result from the Normal RAG pipeline for one query."""
    query: str
    sources: list[RetrievedSource]
    # Timing breakdown (ms)
    latency_embed_ms: float = 0.0
    latency_dense_ms: float = 0.0
    latency_bm25_ms: float = 0.0
    latency_fusion_ms: float = 0.0
    latency_rerank_ms: float = 0.0
    latency_total_ms: float = 0.0


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

class NormalRAGPipeline:
    """
    Full Normal RAG retrieval pipeline.

    Args:
        use_dense:    Include dense (Qdrant) retrieval (default True)
        use_bm25:     Include BM25 sparse retrieval (default True)
        use_fusion:   Apply RRF to merge dense + BM25 (default True)
        use_reranker: Apply neural reranker as final step (default True)
        candidate_k:  How many candidates to fetch per retriever before reranking
        final_top_k:  How many results to return after reranking
        rrf_k:        RRF constant (default 60)

    Setting use_bm25=False, use_fusion=False, use_reranker=False gives
    dense-only retrieval. Setting use_dense=False, use_bm25=True gives
    BM25-only retrieval — both useful for ablation experiments.
    """

    def __init__(
        self,
        use_dense: bool = True,
        use_bm25: bool = True,
        use_fusion: bool = True,
        use_reranker: bool = True,
        candidate_k: int = 10,
        final_top_k: int = 5,
        rrf_k: int = 60,
        bm25_chunks_path: str | None = None,
    ) -> None:
        self.use_dense = use_dense
        self.use_bm25 = use_bm25
        self.use_fusion = use_fusion
        self.use_reranker = use_reranker
        self.candidate_k = candidate_k
        self.final_top_k = final_top_k

        print("Initializing Normal RAG Pipeline...")

        if use_dense:
            self.embedder = Embedder()
            self.vector_store = VectorStore()
        else:
            self.embedder = None
            self.vector_store = None

        if use_bm25:
            # bm25_chunks_path selects the per-corpus BM25 index; None = default (corpus 1)
            self.bm25 = SparseRetriever(bm25_chunks_path) if bm25_chunks_path else SparseRetriever()
            self.bm25.load()
        else:
            self.bm25 = None

        if use_fusion:
            self.fusion = RRFusion(k=rrf_k)
        else:
            self.fusion = None

        if use_reranker:
            self.reranker = Reranker()
        else:
            self.reranker = None

        print("Pipeline ready.\n")

    def retrieve(self, query: str, top_k: int | None = None) -> NormalRAGResult:
        """
        Run the full retrieval pipeline for a query.

        Args:
            query:  Natural language query
            top_k:  Override final_top_k if provided

        Returns:
            NormalRAGResult with sources + timing breakdown
        """
        final_k = top_k or self.final_top_k
        t_start = time.time()

        # ------------------------------------------------------------------
        # Step 1: Embed query (skipped in BM25-only mode)
        # ------------------------------------------------------------------
        latency_embed = 0.0
        if self.use_dense and self.embedder:
            t0 = time.time()
            query_vector = self.embedder.embed_query(query)
            latency_embed = (time.time() - t0) * 1000
        else:
            query_vector = None

        # ------------------------------------------------------------------
        # Step 2: Dense retrieval (Qdrant) — skipped in BM25-only mode
        # ------------------------------------------------------------------
        latency_dense = 0.0
        dense_results = []
        if self.use_dense and self.vector_store and query_vector is not None:
            t0 = time.time()
            dense_results = self.vector_store.search(query_vector, top_k=self.candidate_k)
            latency_dense = (time.time() - t0) * 1000

        # ------------------------------------------------------------------
        # Step 3: BM25 sparse retrieval (optional)
        # ------------------------------------------------------------------
        latency_bm25 = 0.0
        bm25_results = []
        if self.use_bm25 and self.bm25:
            t0 = time.time()
            bm25_results = self.bm25.search(query, top_k=self.candidate_k)
            latency_bm25 = (time.time() - t0) * 1000

        # ------------------------------------------------------------------
        # Step 4: RRF fusion (optional; only meaningful when both retrievers ran)
        # ------------------------------------------------------------------
        latency_fusion = 0.0
        if self.use_fusion and self.fusion and dense_results and bm25_results:
            t0 = time.time()
            candidates = self.fusion.fuse(
                dense_results, bm25_results, top_k=self.candidate_k
            )
            latency_fusion = (time.time() - t0) * 1000
        elif bm25_results and not dense_results:
            candidates = bm25_results  # BM25-only mode
        else:
            candidates = dense_results

        # ------------------------------------------------------------------
        # Step 5: Neural reranker (optional)
        # ------------------------------------------------------------------
        latency_rerank = 0.0
        if self.use_reranker and self.reranker:
            t0 = time.time()
            # Rerank ALL candidates so we have the full scored pool for diversification
            reranked = self.reranker.rerank(query, candidates, top_k=len(candidates))
            latency_rerank = (time.time() - t0) * 1000
        else:
            reranked = candidates

        # ------------------------------------------------------------------
        # Step 6: Per-doc diversification (MMR-lite, soft 60% per-doc cap)
        # Prevents one doc from consuming all top_k slots when query terms are
        # doc-specific. Falls back to highest-scored if cap leaves us under top_k.
        # ------------------------------------------------------------------
        final_results = self._diversify_by_doc(reranked, final_k)

        latency_total = (time.time() - t_start) * 1000

        # ------------------------------------------------------------------
        # Build result objects
        # ------------------------------------------------------------------
        sources = [
            RetrievedSource(
                chunk_id=r.get("chunk_id", ""),
                doc_name=r.get("doc_name", ""),
                page_number=r.get("page_number", 0),
                section=r.get("section", ""),
                section_level=r.get("section_level", 0),
                text=r.get("text", ""),
                char_start=r.get("char_start", 0),
                char_end=r.get("char_end", 0),
                dense_score=r.get("score", 0.0),
                bm25_score=r.get("bm25_score", 0.0),
                rrf_score=r.get("rrf_score", 0.0),
                rerank_score=r.get("rerank_score", 0.0),
                title_boost=r.get("title_boost", 0.0),
                final_score=r.get("final_score", r.get("rerank_score", 0.0)),
                source_ranks=r.get("source_ranks", []),
            )
            for r in final_results
        ]

        return NormalRAGResult(
            query=query,
            sources=sources,
            latency_embed_ms=round(latency_embed, 2),
            latency_dense_ms=round(latency_dense, 2),
            latency_bm25_ms=round(latency_bm25, 2),
            latency_fusion_ms=round(latency_fusion, 2),
            latency_rerank_ms=round(latency_rerank, 2),
            latency_total_ms=round(latency_total, 2),
        )

    @staticmethod
    def _diversify_by_doc(
        candidates: list[dict],
        top_k: int,
        max_per_doc_pct: float = 0.6,
    ) -> list[dict]:
        """
        Pick top_k results greedily by score with a soft per-doc cap.

        Why: when a query has doc-specific terms (e.g. "export controls"), the
        reranker can place all top_k results in one doc even when other docs
        have relevant content. The cap prevents single-doc domination.

        Algorithm:
          - Cap = ceil(top_k * max_per_doc_pct). For top_k=5, cap=3.
          - Walk reranked candidates in score order; skip any that would exceed
            the doc's cap.
          - If top_k is not filled (e.g. only one doc has candidates), fall
            back to the highest-scored skipped candidates.

        Behaviour at single-doc scale (Doc 1 only) is identical to no
        diversification — the skipped fallback fills with the same doc.
        """
        if not candidates:
            return []

        cap = max(1, int(top_k * max_per_doc_pct + 0.5))

        selected: list[dict] = []
        skipped: list[dict] = []
        doc_count: dict[str, int] = {}

        for c in candidates:
            doc = c.get("doc_name", "")
            if doc_count.get(doc, 0) >= cap:
                skipped.append(c)
                continue
            selected.append(c)
            doc_count[doc] = doc_count.get(doc, 0) + 1
            if len(selected) >= top_k:
                return selected

        # Underfilled — fill with highest-scored skipped (still in score order)
        for c in skipped:
            if len(selected) >= top_k:
                break
            selected.append(c)

        return selected[:top_k]


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pipeline = NormalRAGPipeline(
        use_bm25=True,
        use_fusion=True,
        use_reranker=True,
        candidate_k=10,
        final_top_k=5,
    )

    query = "What is the leave policy for faculty members?"
    result = pipeline.retrieve(query)

    print(f"Query: {result.query}\n")
    print(f"Timing:")
    print(f"  Embed:   {result.latency_embed_ms:.1f}ms")
    print(f"  Dense:   {result.latency_dense_ms:.1f}ms")
    print(f"  BM25:    {result.latency_bm25_ms:.1f}ms")
    print(f"  Fusion:  {result.latency_fusion_ms:.1f}ms")
    print(f"  Rerank:  {result.latency_rerank_ms:.1f}ms")
    print(f"  Total:   {result.latency_total_ms:.1f}ms\n")

    print("=== Sources ===\n")
    for i, src in enumerate(result.sources, 1):
        print(f"[Source {i}]")
        print(f"  Doc:     {src.doc_name}")
        print(f"  Page:    {src.page_number}")
        print(f"  Section: {src.section}")
        print(f"  Chars:   {src.char_start}-{src.char_end}")
        print(f"  Scores:  dense={src.dense_score:.4f} | rrf={src.rrf_score:.4f} | rerank={src.rerank_score:.4f}")
        print(f"  Text:    {src.text[:200]}...")
        print()
