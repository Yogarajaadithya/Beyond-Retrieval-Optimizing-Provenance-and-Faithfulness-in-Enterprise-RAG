"""
reranker.py

Neural cross-encoder reranker — final ranking step in Normal RAG pipeline.

Takes the top-k fused candidates (from RRF) and re-scores each one by
jointly encoding the query + chunk text through a cross-encoder model.

Cross-encoder vs bi-encoder (embeddings):
- Bi-encoder: query and chunk encoded separately → fast but less accurate
- Cross-encoder: query + chunk encoded TOGETHER → slower but much more accurate
- Used as a final reranking step over a small candidate set (top 10-20)

Model: cross-encoder/ms-marco-MiniLM-L-6-v2 (fast, good quality)
"""

from sentence_transformers import CrossEncoder


RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


class Reranker:
    """
    Neural cross-encoder reranker using sentence-transformers.

    Usage:
        reranker = Reranker()
        reranked = reranker.rerank(query, candidates, top_k=5)
    """

    def __init__(self, model_name: str = RERANKER_MODEL) -> None:
        print(f"Loading reranker model '{model_name}'...")
        # device="cpu" + low_cpu_mem_usage=False forces eager weight loading
        # (transformers 5.x defaults to meta-device init which breaks .to()).
        self.model = CrossEncoder(
            model_name,
            device="cpu",
            model_kwargs={"low_cpu_mem_usage": False},
        )
        print("Reranker ready.")

    def rerank(self, query: str, candidates: list[dict], top_k: int = 5) -> list[dict]:
        """
        Re-score and re-rank candidates using the cross-encoder + section title boost.

        Args:
            query:      The user's query string
            candidates: List of result dicts (each must have 'text' field)
            top_k:      How many top results to return after reranking

        Returns:
            Top-k results sorted by final score descending.
            Each result gets 'rerank_score', 'title_boost', and 'final_score' fields.
        """
        if not candidates:
            return []

        # Build (query, passage) pairs for the cross-encoder
        pairs = [(query, c["text"]) for c in candidates]

        # Score all pairs — returns a list of floats
        scores = self.model.predict(pairs)

        # Section title boost: reward chunks whose section heading overlaps with query keywords
        query_tokens = set(query.lower().split())
        stopwords = {"a", "an", "the", "is", "in", "on", "at", "of", "for", "to", "and", "or", "which", "where", "what", "how", "page"}
        query_keywords = query_tokens - stopwords

        scored = []
        for candidate, score in zip(candidates, scores):
            section = (candidate.get("section") or "").lower()
            section_tokens = set(section.split())

            # Count how many query keywords appear in the section title
            overlap = len(query_keywords & section_tokens)
            title_boost = overlap * 0.5  # 0.5 boost per matching keyword

            final_score = float(score) + title_boost

            scored.append({
                **candidate,
                "rerank_score": float(score),
                "title_boost":  title_boost,
                "final_score":  final_score,
            })

        scored.sort(key=lambda x: x["final_score"], reverse=True)

        return scored[:top_k]


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from src.embedding.embedder import Embedder
    from src.storage.vector_store import VectorStore
    from src.normal_rag.sparse_retriever import SparseRetriever
    from src.normal_rag.rank_fusion import RRFusion

    query = "What is the mission of the University of Michigan?"
    print(f"Query: {query}\n")

    # Step 1: Dense retrieval
    embedder = Embedder()
    store = VectorStore()
    vector = embedder.embed_query(query)
    dense_results = store.search(vector, top_k=10)

    # Step 2: BM25 retrieval
    bm25 = SparseRetriever()
    bm25.load()
    bm25_results = bm25.search(query, top_k=10)

    # Step 3: RRF fusion
    fusion = RRFusion(k=60)
    fused = fusion.fuse(dense_results, bm25_results, top_k=10)

    # Step 4: Rerank
    reranker = Reranker()
    reranked = reranker.rerank(query, fused, top_k=5)

    print("=== Final Reranked Results ===\n")
    for i, r in enumerate(reranked, 1):
        print(f"Result {i} | Rerank Score: {r['rerank_score']:.4f} | RRF: {r.get('rrf_score', 'N/A')}")
        print(f"  Page:    {r['page_number']}")
        print(f"  Section: {r['section']}")
        print(f"  Text:    {r['text'][:150]}...")
        print()
