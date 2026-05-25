"""
rank_fusion.py

Reciprocal Rank Fusion (RRF) — merges dense (Qdrant) and sparse (BM25)
retrieval results into a single ranked list.

RRF Formula:
    RRF_score(d) = Σ 1 / (k + rank(d))
    where k=60 (standard constant), rank is 1-based position in each list.

Why RRF?
- Score scales are incompatible (cosine 0-1 vs BM25 0-∞)
- RRF only uses rank positions, not raw scores — scale-invariant
- Simple, robust, works well in practice
"""


RRF_K = 60  # Standard RRF constant (higher = less emphasis on top ranks)


class RRFusion:
    """
    Combines results from multiple retrievers using Reciprocal Rank Fusion.

    Usage:
        fusion = RRFusion(k=60)
        merged = fusion.fuse(dense_results, bm25_results, top_k=5)
    """

    def __init__(self, k: int = RRF_K) -> None:
        self.k = k

    def fuse(
        self,
        *result_lists: list[dict],
        top_k: int = 5,
    ) -> list[dict]:
        """
        Fuse any number of ranked result lists using RRF.

        Args:
            *result_lists: Each is a list of result dicts sorted by score desc.
                           Each dict must have a 'chunk_id' field.
            top_k:         Number of results to return after fusion.

        Returns:
            Merged list of top_k results sorted by RRF score descending.
            Each result includes 'rrf_score' and 'source_ranks' for transparency.
        """
        # Accumulate RRF scores keyed by chunk_id
        rrf_scores: dict[str, float] = {}
        # Store the full result dict for each chunk_id (from first list that has it)
        result_store: dict[str, dict] = {}
        # Track which rank each chunk appeared at in each list
        source_ranks: dict[str, list[int]] = {}

        for list_idx, results in enumerate(result_lists):
            for rank_0based, result in enumerate(results):
                chunk_id = result.get("chunk_id")
                if not chunk_id:
                    continue

                rank_1based = rank_0based + 1
                rrf_contribution = 1.0 / (self.k + rank_1based)

                rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + rrf_contribution

                if chunk_id not in result_store:
                    result_store[chunk_id] = result
                    source_ranks[chunk_id] = []

                source_ranks[chunk_id].append(rank_1based)

        # Sort by RRF score descending
        sorted_ids = sorted(rrf_scores, key=lambda cid: rrf_scores[cid], reverse=True)

        fused = []
        for chunk_id in sorted_ids[:top_k]:
            result = result_store[chunk_id].copy()
            result["rrf_score"] = round(rrf_scores[chunk_id], 6)
            result["source_ranks"] = source_ranks[chunk_id]
            fused.append(result)

        return fused


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from src.embedding.embedder import Embedder
    from src.storage.vector_store import VectorStore
    from src.normal_rag.sparse_retriever import SparseRetriever

    query = "What is the mission of the University of Michigan?"
    print(f"Query: {query}\n")

    # Dense retrieval
    embedder = Embedder()
    store = VectorStore()
    vector = embedder.embed_query(query)
    dense_results = store.search(vector, top_k=10)

    # BM25 retrieval
    bm25 = SparseRetriever()
    bm25.load()
    bm25_results = bm25.search(query, top_k=10)

    # Fuse
    fusion = RRFusion(k=60)
    fused = fusion.fuse(dense_results, bm25_results, top_k=5)

    print("=== RRF Fused Results ===\n")
    for i, r in enumerate(fused, 1):
        print(f"Result {i} | RRF Score: {r['rrf_score']:.6f} | Source ranks: {r['source_ranks']}")
        print(f"  Page:    {r['page_number']}")
        print(f"  Section: {r['section']}")
        print(f"  Text:    {r['text'][:150]}...")
        print()
