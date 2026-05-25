"""
ingest.py

Main ingestion script — runs the full pipeline:
    1. Load LlamaParse JSON → PageDocuments
    2. Chunk with chosen strategy
    3. Embed all chunks via Azure OpenAI
    4. Push to Qdrant Cloud

Usage:
    python ingest.py                          # uses defaults
    python ingest.py --strategy hierarchical  # fixed | section | hierarchical | semantic
    python ingest.py --recreate               # wipe and recreate Qdrant collection
"""

import argparse
import json
from pathlib import Path

from src.ingestion.document_loader import DocumentLoader
from src.ingestion.chunker import Chunker, ChunkStrategy
from src.embedding.embedder import Embedder
from src.storage.vector_store import VectorStore


DEFAULT_INPUT = Path("data/documents/Doc_1/Faculty Handbook.json")
PROCESSED_PATH = Path("data/processed")


def run_ingestion(input_path: Path, strategy: str = "hierarchical", recreate: bool = False) -> None:

    print("=" * 60)
    print(f"Starting ingestion | input={input_path.name} | strategy={strategy} | recreate={recreate}")
    print("=" * 60)

    # ------------------------------------------------------------------
    # Step 1: Load document
    # ------------------------------------------------------------------
    print("\n[1/4] Loading document...")
    loader = DocumentLoader(input_path)
    pages = loader.load()
    print(f"  Loaded {len(pages)} pages from '{input_path.name}'")

    # ------------------------------------------------------------------
    # Step 2: Chunk
    # ------------------------------------------------------------------
    print(f"\n[2/4] Chunking with strategy='{strategy}'...")
    chunker = Chunker(
        strategy=ChunkStrategy(strategy),
        chunk_size=1000,
        chunk_overlap=200,
    )
    chunks = chunker.chunk(pages)
    print(f"  Produced {len(chunks)} chunks")

    # Save chunks to disk for inspection
    PROCESSED_PATH.mkdir(parents=True, exist_ok=True)
    chunks_file = PROCESSED_PATH / f"chunks_{strategy}.json"
    with open(chunks_file, "w", encoding="utf-8") as f:
        json.dump([c.model_dump() for c in chunks], f, indent=2, ensure_ascii=False)
    print(f"  Saved chunks to {chunks_file}")

    # ------------------------------------------------------------------
    # Step 3: Embed
    # ------------------------------------------------------------------
    print(f"\n[3/4] Embedding {len(chunks)} chunks...")
    embedder = Embedder()
    embeddings = embedder.embed_chunks(chunks)
    print(f"  Got {len(embeddings)} embeddings (dim={len(embeddings[0])})")

    # ------------------------------------------------------------------
    # Step 4: Push to Qdrant
    # ------------------------------------------------------------------
    print("\n[4/4] Pushing to Qdrant Cloud...")
    store = VectorStore()
    store.create_collection(recreate=recreate)
    store.upsert(chunks, embeddings)

    info = store.collection_info()
    print(f"\nDone! Qdrant collection '{info['name']}': {info['points_count']} points")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run RAG ingestion pipeline")
    parser.add_argument(
        "--input",
        type=str,
        default=str(DEFAULT_INPUT),
        help="Path to the LlamaParse JSON file to ingest",
    )
    parser.add_argument(
        "--strategy",
        type=str,
        default="hierarchical",
        choices=["fixed", "section", "hierarchical", "semantic"],
        help="Chunking strategy to use",
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="Wipe and recreate the Qdrant collection before ingesting",
    )
    args = parser.parse_args()
    run_ingestion(input_path=Path(args.input), strategy=args.strategy, recreate=args.recreate)
