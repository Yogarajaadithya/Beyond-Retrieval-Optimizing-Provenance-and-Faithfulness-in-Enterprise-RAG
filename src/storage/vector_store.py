"""
vector_store.py

Handles all Qdrant Cloud operations:
    - Create / reset collection
    - Upsert chunks (vector + provenance payload)
    - Search by query vector
    - Delete collection

Each point stored in Qdrant:
    - id:      deterministic uuid5 of (doc_name|chunk_index|char_start|char_end)
               — stable across re-ingestion so re-runs overwrite, not duplicate
    - vector:  embedding of chunk text (1536-dim for ada-002)
    - payload: doc_name, page_number, section, section_level,
               text, char_start, char_end, chunk_index, strategy
"""

import os
import uuid
from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    PayloadSchemaType,
)
from src.ingestion.chunker import Chunk

load_dotenv()

# Embedding dimension for text-embedding-ada-002
EMBEDDING_DIM = 1536


class VectorStore:
    """
    Wrapper around Qdrant Cloud for storing and retrieving chunk embeddings.

    Usage:
        store = VectorStore()
        store.create_collection()
        store.upsert(chunks, embeddings)
        results = store.search(query_vector, top_k=5)
    """

    def __init__(self, collection_name: str | None = None) -> None:
        self.collection_name = collection_name or os.getenv(
            "QDRANT_COLLECTION", "faculty_handbook"
        )
        self.client = QdrantClient(
            url=os.getenv("QDRANT_URL"),
            api_key=os.getenv("QDRANT_API_KEY"),
        )

    # ------------------------------------------------------------------
    # Collection management
    # ------------------------------------------------------------------

    def create_collection(self, recreate: bool = False) -> None:
        """
        Create the Qdrant collection.
        If recreate=True, drops and recreates it (use for fresh ingestion).
        """
        existing = [c.name for c in self.client.get_collections().collections]

        if self.collection_name in existing:
            if recreate:
                self.client.delete_collection(self.collection_name)
                print(f"Deleted existing collection '{self.collection_name}'")
            else:
                print(f"Collection '{self.collection_name}' already exists — skipping create")
                return

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(
                size=EMBEDDING_DIM,
                distance=Distance.COSINE,
            ),
        )
        print(f"Created collection '{self.collection_name}' (dim={EMBEDDING_DIM}, cosine)")
        self.ensure_payload_indexes()

    def ensure_payload_indexes(self) -> None:
        """Create the payload indexes retrieval + Graph-RAG chunk-pull rely on.

        Filtering a scroll/search by doc_name or page_number REQUIRES a payload
        index in Qdrant (else it 400s). Idempotent — safe to call on an existing
        collection that already has them.
        """
        for field, schema in (("doc_name", PayloadSchemaType.KEYWORD),
                               ("page_number", PayloadSchemaType.INTEGER)):
            try:
                self.client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name=field,
                    field_schema=schema,
                )
                print(f"  Payload index ensured: {field} ({schema})")
            except Exception as e:
                # already exists / benign — don't fail ingestion over it
                print(f"  Payload index {field}: {str(e)[:80]}")

    def delete_collection(self) -> None:
        """Drop the collection entirely."""
        self.client.delete_collection(self.collection_name)
        print(f"Deleted collection '{self.collection_name}'")

    def collection_info(self) -> dict:
        """Return basic info about the collection."""
        info = self.client.get_collection(self.collection_name)
        return {
            "name": self.collection_name,
            "points_count": info.points_count,
            "status": str(info.status),
        }

    # ------------------------------------------------------------------
    # Upsert
    # ------------------------------------------------------------------

    def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        """
        Store chunks with their embeddings in Qdrant.

        Args:
            chunks:     List of Chunk objects (provenance metadata)
            embeddings: Corresponding list of embedding vectors
        """
        assert len(chunks) == len(embeddings), \
            f"Mismatch: {len(chunks)} chunks vs {len(embeddings)} embeddings"

        points = [
            PointStruct(
                # Deterministic point id derived from stable chunk identity
                # (doc + position), NOT a fresh random UUID. This makes re-ingestion
                # idempotent: the same chunk maps to the same point id and overwrites
                # instead of creating a duplicate. (chunk.chunk_id is a random uuid4
                # regenerated each run, so it cannot serve as the dedup key.)
                id=str(uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"{chunk.doc_name}|{chunk.chunk_index}|{chunk.char_start}|{chunk.char_end}",
                )),
                vector=embedding,
                payload={
                    "chunk_id":      chunk.chunk_id,
                    "doc_name":      chunk.doc_name,
                    "page_number":   chunk.page_number,
                    "section":       chunk.section,
                    "section_level": chunk.section_level,
                    "text":          chunk.text,
                    "char_start":    chunk.char_start,
                    "char_end":      chunk.char_end,
                    "chunk_index":   chunk.chunk_index,
                    "strategy":      chunk.strategy,
                },
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]

        # Upsert in batches of 100
        batch_size = 100
        for i in range(0, len(points), batch_size):
            batch = points[i : i + batch_size]
            self.client.upsert(collection_name=self.collection_name, points=batch)
            print(f"  Upserted batch {i // batch_size + 1} ({len(batch)} points)")

        print(f"Total upserted: {len(points)} chunks into '{self.collection_name}'")

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(
        self,
        query_vector: list[float],
        top_k: int = 5,
        filter_doc: str | None = None,
    ) -> list[dict]:
        """
        Search for the most similar chunks to a query vector.

        Args:
            query_vector: Embedding of the query
            top_k:        Number of results to return
            filter_doc:   Optional — filter results to a specific doc_name

        Returns:
            List of dicts with score + full provenance payload
        """
        query_filter = None
        if filter_doc:
            query_filter = Filter(
                must=[FieldCondition(key="doc_name", match=MatchValue(value=filter_doc))]
            )

        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        ).points

        return [
            {
                "score":         hit.score,
                "chunk_id":      hit.payload.get("chunk_id"),
                "doc_name":      hit.payload.get("doc_name"),
                "page_number":   hit.payload.get("page_number"),
                "section":       hit.payload.get("section"),
                "section_level": hit.payload.get("section_level"),
                "text":          hit.payload.get("text"),
                "char_start":    hit.payload.get("char_start"),
                "char_end":      hit.payload.get("char_end"),
                "strategy":      hit.payload.get("strategy"),
            }
            for hit in results
        ]

    def get_chunks_by_page(self, page_number: int, limit: int = 10, doc_name: str | None = None) -> list[dict]:
        """
        Retrieve all chunks stored for a specific page number using Qdrant scroll
        (no vector needed — pure metadata filter).

        Args:
            page_number: The page number to look up
            limit:       Max chunks to return for that page
            doc_name:    Optional — when provided, only return chunks from this document.
                         Required at multi-doc scale since the same page_number exists
                         in multiple docs.

        Returns:
            List of chunk dicts with text + provenance
        """
        conditions = [FieldCondition(key="page_number", match=MatchValue(value=page_number))]
        if doc_name:
            conditions.append(FieldCondition(key="doc_name", match=MatchValue(value=doc_name)))
        page_filter = Filter(must=conditions)
        results, _ = self.client.scroll(
            collection_name=self.collection_name,
            scroll_filter=page_filter,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        return [
            {
                "chunk_id":    hit.payload.get("chunk_id"),
                "doc_name":    hit.payload.get("doc_name"),
                "page_number": hit.payload.get("page_number"),
                "section":     hit.payload.get("section"),
                "text":        hit.payload.get("text"),
                "char_start":  hit.payload.get("char_start"),
                "char_end":    hit.payload.get("char_end"),
            }
            for hit in results
        ]


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    store = VectorStore()
    print("Collections:", store.client.get_collections())
    store.create_collection(recreate=False)
    print("Info:", store.collection_info())
