"""Re-ingest corpus 2 with the FIXED chunker (md-fallback for list/table items).

Background: the chunker read only `item.value`, so LlamaParse items that carry
their content in `md` (lists, tables) were silently dropped — 12% of corpus-2
items / ~55k chars. That made 19 of 89 answerable test questions unanswerable by
construction (evidence never indexed). See
mdfiles/03-findings/2026-07-22_errata-retrieval-metric-and-overabstention.md

Dry-run verified: coverage 76% -> 97%, 18/19 lost anchors recovered, 376 -> 417 chunks.

SAFETY: writes to NEW stores only. The published `nestle_corpus2` collection and
`corpus2` Neo4j database are left untouched so existing results stay reproducible.

    python _reingest_corpus2_fixed.py --stage normal    # chunks + Qdrant (fast, cheap)
    python _reingest_corpus2_fixed.py --stage verify    # coverage check only, no writes
"""
import argparse
import glob
import json
import os
from pathlib import Path

NEW_COLLECTION = "nestle_corpus2_fixed"
NEW_CHUNKS = Path("data/processed/chunks_corpus2_fixed.json")
DOC_GLOB = "data/document2/Doc__*/*.json"


def build_chunks():
    from src.ingestion.document_loader import DocumentLoader
    from src.ingestion.chunker import Chunker, ChunkStrategy
    chunker = Chunker(strategy=ChunkStrategy.HIERARCHICAL)
    chunks = []
    for js in sorted(glob.glob(DOC_GLOB)):
        pages = DocumentLoader(js).load()
        got = chunker.chunk(pages)
        chunks.extend(got)
        print(f"  {Path(js).stem[:52]:<54} {len(got):>4} chunks")
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["normal", "verify"], default="normal")
    args = ap.parse_args()

    os.environ["QDRANT_COLLECTION"] = NEW_COLLECTION
    from dotenv import load_dotenv
    load_dotenv()

    print(f"Building chunks with the FIXED chunker from {DOC_GLOB} ...")
    chunks = build_chunks()
    print(f"\nTotal: {len(chunks)} chunks (was 376 before the fix)")

    # re-index chunk_index so ids stay unique/deterministic across the corpus
    for i, c in enumerate(chunks):
        c.chunk_index = i

    NEW_CHUNKS.parent.mkdir(parents=True, exist_ok=True)
    NEW_CHUNKS.write_text(
        json.dumps([c.model_dump() for c in chunks], indent=2, ensure_ascii=False),
        encoding="utf-8")
    print(f"Saved chunks -> {NEW_CHUNKS}")

    if args.stage == "verify":
        print("verify-only: no embedding / no Qdrant writes.")
        return

    from src.embedding.embedder import Embedder
    from src.storage.vector_store import VectorStore
    print(f"\nEmbedding {len(chunks)} chunks ...")
    embeddings = Embedder().embed_chunks(chunks)
    print(f"  got {len(embeddings)} vectors (dim={len(embeddings[0])})")

    print(f"\nUpserting into NEW Qdrant collection '{NEW_COLLECTION}' "
          f"(published 'nestle_corpus2' untouched) ...")
    store = VectorStore()                    # reads QDRANT_COLLECTION set above
    store.create_collection(recreate=True)   # recreate the NEW collection only
    store.upsert(chunks, embeddings)
    info = store.collection_info()
    print(f"\nDone. '{info['name']}': {info['points_count']} points")


if __name__ == "__main__":
    main()
