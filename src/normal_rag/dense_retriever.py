"""
dense_retriever.py

Dense vector retrieval using Qdrant Cloud.

Takes a query, embeds it via Azure OpenAI ada-002, and searches the Qdrant
collection for the most semantically similar chunks.

This is the first retrieval stage in the Normal RAG pipeline — its results
are later fused with BM25 results via Reciprocal Rank Fusion.
"""

from src.embedding.embedder import Embedder
from src.storage.vector_store import VectorStore


class DenseRetriever:
    """
    Dense semantic retrieval over the Qdrant vector store.

    Usage:
        retriever = DenseRetriever()
        results = retriever.search("what is the leave policy?", top_k=10)
    """

    def __init__(self) -> None:
        self.embedder = Embedder()
        self.store = VectorStore()

    def search(self, query: str, top_k: int = 10, doc_name: str | None = None) -> list[dict]:
        """
        Embed the query and retrieve the top-k most similar chunks.

        Args:
            query:    Natural language query string
            top_k:    Number of results to return
            doc_name: Optional filter — restrict search to a specific document

        Returns:
            List of dicts with dense score + full provenance metadata,
            sorted by similarity score descending.
        """
        vector = self.embedder.embed_query(query)
        results = self.store.search(vector, top_k=top_k, doc_name=doc_name)
        return results


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    retriever = DenseRetriever()

    query = "What is the mission of the University of Michigan?"
    print(f"Query: {query}\n")

    results = retriever.search(query, top_k=5)
    for i, r in enumerate(results, 1):
        print(f"Result {i} | Score: {r['score']:.4f}")
        print(f"  Page:    {r['page_number']}")
        print(f"  Section: {r['section']}")
        print(f"  Text:    {r['text'][:150]}...")
        print()
