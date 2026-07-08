"""
sparse_retriever.py

BM25 keyword-based retrieval over the chunked document corpus.
Complements dense vector search — finds chunks with exact keyword matches
that semantic search might miss.

Works entirely offline (no API calls). Loads chunks from the saved JSON
produced by the ingestion pipeline.
"""

import json
import re
from pathlib import Path
from rank_bm25 import BM25Okapi


# Per-corpus BM25 chunk indexes (rebuilt from Qdrant payloads). Default = corpus 1.
# The old shared chunks_hierarchical.json was overwritten per-doc at ingest time and
# is unreliable; callers should pass an explicit per-corpus path (see api/routes/query.py).
CHUNKS_PATH = Path("data/processed/chunks_corpus1.json")


class SparseRetriever:
    """
    BM25 retriever over the saved chunk corpus.

    Usage:
        retriever = SparseRetriever()
        retriever.load()
        results = retriever.search("leave policy faculty", top_k=5)
    """

    def __init__(self, chunks_path: str | Path = CHUNKS_PATH) -> None:
        self.chunks_path = Path(chunks_path)
        self.chunks: list[dict] = []
        self.bm25: BM25Okapi | None = None

    # ------------------------------------------------------------------
    # Build index
    # ------------------------------------------------------------------

    def load(self) -> None:
        """
        Load chunks from disk and build the BM25 index.
        Call this once before searching.
        """
        with open(self.chunks_path, "r", encoding="utf-8") as f:
            self.chunks = json.load(f)

        tokenized = [self._tokenize(chunk["text"]) for chunk in self.chunks]
        self.bm25 = BM25Okapi(tokenized)
        print(f"BM25 index built over {len(self.chunks)} chunks")

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """
        Search for the most relevant chunks using BM25 keyword scoring.

        Args:
            query:  Natural language query string
            top_k:  Number of top results to return

        Returns:
            List of dicts with bm25_score + full provenance metadata,
            sorted by score descending.
        """
        if self.bm25 is None:
            raise RuntimeError("Call load() before searching.")

        tokenized_query = self._tokenize(query)
        scores = self.bm25.get_scores(tokenized_query)

        # Get top-k indices sorted by score descending
        top_indices = sorted(
            range(len(scores)), key=lambda i: scores[i], reverse=True
        )[:top_k]

        results = []
        for idx in top_indices:
            chunk = self.chunks[idx]
            results.append({
                "bm25_score":    float(scores[idx]),
                "chunk_id":      chunk.get("chunk_id"),
                "doc_name":      chunk.get("doc_name"),
                "page_number":   chunk.get("page_number"),
                "section":       chunk.get("section"),
                "section_level": chunk.get("section_level"),
                "text":          chunk.get("text"),
                "char_start":    chunk.get("char_start"),
                "char_end":      chunk.get("char_end"),
                "strategy":      chunk.get("strategy"),
            })

        return results

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _tokenize(self, text: str) -> list[str]:
        """
        Lowercase and split text into tokens.
        Removes punctuation and short tokens.
        """
        text = text.lower()
        tokens = re.findall(r'\b[a-z][a-z0-9]*\b', text)
        return [t for t in tokens if len(t) > 2]  # skip 1-2 char tokens


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    retriever = SparseRetriever()
    retriever.load()

    query = "What is the mission of the University of Michigan?"
    print(f"\nQuery: {query}\n")
    results = retriever.search(query, top_k=5)

    for i, r in enumerate(results, 1):
        print(f"Result {i} | BM25 Score: {r['bm25_score']:.4f}")
        print(f"  Page:    {r['page_number']}")
        print(f"  Section: {r['section']}")
        print(f"  Text:    {r['text'][:150]}...")
        print()
