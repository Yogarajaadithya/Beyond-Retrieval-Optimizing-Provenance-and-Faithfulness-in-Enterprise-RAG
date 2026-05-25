"""
embedder.py

Handles all embedding operations using Azure OpenAI (text-embedding-ada-002).
Takes chunks or raw text → returns embedding vectors.

Batches requests to stay within Azure's rate limits (max 16 per batch).
"""

import os
import time
from openai import AzureOpenAI
from dotenv import load_dotenv
from src.ingestion.chunker import Chunk

load_dotenv()


class Embedder:
    """
    Embeds text using Azure OpenAI text-embedding-ada-002.

    Usage:
        embedder = Embedder()

        # Embed a list of chunks
        embeddings = embedder.embed_chunks(chunks)

        # Embed a single query string
        vector = embedder.embed_query("What is the leave policy?")
    """

    def __init__(self) -> None:
        self.client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_EMBEDDINGS_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_EMBEDDINGS_API_VERSION"),
            azure_endpoint=os.getenv("AZURE_OPENAI_EMBEDDINGS_ENDPOINT"),
        )
        self.deployment = os.getenv("AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT", "embeddings")
        self.batch_size = 16      # Azure max batch size
        self.retry_delay = 5      # seconds to wait on rate limit error

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def embed_chunks(self, chunks: list[Chunk]) -> list[list[float]]:
        """
        Embed a list of Chunk objects.
        Returns a list of vectors in the same order as the input chunks.
        """
        texts = [chunk.text for chunk in chunks]
        print(f"Embedding {len(texts)} chunks in batches of {self.batch_size}...")
        return self._embed_texts(texts)

    def embed_query(self, query: str) -> list[float]:
        """
        Embed a single query string.
        Returns a single vector.
        """
        results = self._embed_texts([query])
        return results[0]

    # ------------------------------------------------------------------
    # Internal batching logic
    # ------------------------------------------------------------------

    def _embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a list of texts in batches.
        Handles rate limiting with automatic retry.
        """
        all_embeddings: list[list[float]] = []
        total_batches = (len(texts) + self.batch_size - 1) // self.batch_size

        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            batch_num = i // self.batch_size + 1
            print(f"  Batch {batch_num}/{total_batches} ({len(batch)} texts)...")

            embeddings = self._embed_batch_with_retry(batch)
            all_embeddings.extend(embeddings)

        return all_embeddings

    def _embed_batch_with_retry(
        self, texts: list[str], max_retries: int = 3
    ) -> list[list[float]]:
        """Embed a single batch with retry on rate limit errors."""
        for attempt in range(max_retries):
            try:
                response = self.client.embeddings.create(
                    input=texts,
                    model=self.deployment,
                )
                # Sort by index to ensure order is preserved
                sorted_data = sorted(response.data, key=lambda x: x.index)
                return [item.embedding for item in sorted_data]

            except Exception as e:
                error_msg = str(e).lower()
                if "rate limit" in error_msg or "429" in error_msg:
                    wait = self.retry_delay * (attempt + 1)
                    print(f"  Rate limit hit — retrying in {wait}s...")
                    time.sleep(wait)
                else:
                    raise e

        raise RuntimeError(f"Failed to embed batch after {max_retries} retries")


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    embedder = Embedder()

    # Test single query embedding
    vector = embedder.embed_query("What is the mission of the university?")
    print(f"Query embedding dim: {len(vector)}")
    print(f"First 5 values: {vector[:5]}")
