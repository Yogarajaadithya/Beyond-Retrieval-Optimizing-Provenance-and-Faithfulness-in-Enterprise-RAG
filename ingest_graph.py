"""
ingest_graph.py — One-shot ingestion script for Graph RAG (lexical-graph schema).

Reads a LlamaParse JSON file, pulls the document's chunks from Qdrant,
extracts entities + relationships using GPT-5.4, and populates the Neo4j
knowledge graph with the layered schema:

    (:Document) ← :PART_OF ← (:Chunk) ← :MENTIONED_IN ← (:Entity)

Prerequisite: Normal RAG ingestion (python ingest.py) must have already
populated Qdrant with this doc's chunks. Graph RAG borrows chunks from
Qdrant rather than re-chunking from JSON.

Usage:
    python ingest_graph.py
    python ingest_graph.py --input "data/documents/Doc_2/Some Doc.json"
    python ingest_graph.py --doc-context "Description of the document domain"
    python ingest_graph.py --pages 20       # test with first 20 pages
    python ingest_graph.py --clear          # wipe entire graph before ingesting
    python ingest_graph.py --yes            # auto-confirm "add more" prompt
    python ingest_graph.py --force          # override idempotency check
"""

import argparse
import sys
import os
from collections import defaultdict
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from src.graph_rag.entity_extractor import extract_from_document
from src.graph_rag.graph_store import GraphStore
from src.storage.vector_store import VectorStore
from qdrant_client.models import Filter, FieldCondition, MatchValue

DEFAULT_INPUT = "data/documents/Doc_1/Faculty Handbook.json"


def _doc_already_ingested(store: GraphStore, doc_name: str) -> int:
    """Return number of chunks for the given doc_name (0 if not yet ingested)."""
    with store.driver.session(database=store.database) as session:
        result = session.run(
            """
            MATCH (d:Document {doc_name: $doc_name})<-[:PART_OF]-(c:Chunk)
            RETURN count(c) AS c
            """,
            doc_name=doc_name,
        )
        return result.single()["c"]


def _pull_chunks_from_qdrant(doc_name: str) -> list[dict]:
    """Fetch all chunks for a doc from Qdrant. Each returned dict carries chunk payload."""
    vector_store = VectorStore()
    flt = Filter(must=[FieldCondition(key="doc_name", match=MatchValue(value=doc_name))])
    results, _ = vector_store.client.scroll(
        collection_name=vector_store.collection_name,
        scroll_filter=flt,
        limit=10000,  # large enough for any single doc
        with_payload=True,
        with_vectors=False,
    )
    return [r.payload for r in results]


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a document into the Neo4j knowledge graph")
    parser.add_argument("--input", type=str, default=DEFAULT_INPUT, help="Path to LlamaParse JSON")
    parser.add_argument("--doc-name", type=str, default=None,
                        help="Doc identifier stored on every chunk/relationship (default: input filename stem)")
    parser.add_argument("--doc-context", type=str, default="",
                        help="One-sentence domain description passed to the extractor for better entity typing")
    parser.add_argument("--pages", type=int, default=None, help="Limit pages (for testing)")
    parser.add_argument("--clear", action="store_true", help="Clear entire graph before ingesting")
    parser.add_argument("--yes", action="store_true",
                        help="Skip the interactive 'Add more / clear / quit' prompt; default to 'add more'")
    parser.add_argument("--force", action="store_true",
                        help="Override idempotency check (allow re-ingest of an already-ingested doc_name)")
    args = parser.parse_args()

    input_path = Path(args.input)
    doc_name = args.doc_name or input_path.stem

    # ------------------------------------------------------------------
    # 1. Connect to Neo4j + initial stats
    # ------------------------------------------------------------------
    print(f"Connecting to Neo4j (database from .env: {os.getenv('NEO4J_DATABASE', 'neo4j')})...")
    store = GraphStore()
    stats = store.get_stats()
    print(f"Current graph: {stats['documents']} docs, {stats['chunks']} chunks, "
          f"{stats['entities']} entities, {stats['relationships']} relationships")

    if args.clear:
        print("Clearing existing graph...")
        store.clear()
        print("Graph cleared.")
        stats = store.get_stats()

    # ------------------------------------------------------------------
    # 2. Idempotency check
    # ------------------------------------------------------------------
    already = _doc_already_ingested(store, doc_name)
    if already > 0 and not args.force:
        print(f"\nERROR: doc_name={doc_name!r} already has {already} chunks ingested.")
        print("Use --force to re-ingest, or --clear to wipe everything first.")
        store.close()
        sys.exit(1)
    if already > 0 and args.force:
        print(f"WARNING: --force in use; doc_name={doc_name!r} already has {already} chunks. Proceeding anyway.")

    if stats["entities"] > 0 and not args.clear and not args.yes:
        print(f"\nGraph already has {stats['entities']} entities (other docs).")
        resp = input("Add more (a), clear and re-ingest (r), or quit (q)? ").strip().lower()
        if resp == "q":
            store.close()
            return
        elif resp == "r":
            store.clear()
            print("Graph cleared.")

    # ------------------------------------------------------------------
    # 3. Pull chunks from Qdrant + upsert Document + Chunks
    # ------------------------------------------------------------------
    print(f"\nPulling chunks for {doc_name!r} from Qdrant...")
    chunks = _pull_chunks_from_qdrant(doc_name)
    if not chunks:
        print(f"\nERROR: No chunks found in Qdrant for doc_name={doc_name!r}.")
        print("Run Normal RAG ingestion first:")
        print(f"  python ingest.py --input {args.input!r}")
        store.close()
        sys.exit(1)
    print(f"  Pulled {len(chunks)} chunks from Qdrant.")

    print("\nUpserting Document + Chunk nodes...")
    store.upsert_document(doc_name)

    # Group chunks by page for fast entity → chunk linking later
    page_to_chunk_ids: dict[int, list[str]] = defaultdict(list)
    for i, payload in enumerate(chunks):
        chunk_id = payload.get("chunk_id", "")
        page = payload.get("page_number", 0)
        store.upsert_chunk(
            chunk_id=chunk_id,
            doc_name=payload.get("doc_name", doc_name),
            page_number=page,
            section=payload.get("section", "") or "",
            section_level=payload.get("section_level", 0) or 0,
            char_start=payload.get("char_start", 0) or 0,
            char_end=payload.get("char_end", 0) or 0,
            text=payload.get("text", "") or "",
            strategy=str(payload.get("strategy", "") or ""),
        )
        page_to_chunk_ids[page].append(chunk_id)
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(chunks)} chunks pushed")
    print(f"  {len(chunks)}/{len(chunks)} chunks pushed [done]")
    print(f"  Indexed {len(page_to_chunk_ids)} distinct pages")

    # ------------------------------------------------------------------
    # 4. Extract entities + relationships using GPT-5.4
    # ------------------------------------------------------------------
    print(f"\nExtracting from: {input_path}")
    print(f"  doc_name:    {doc_name}")
    if args.doc_context:
        print(f"  doc_context: {args.doc_context}")
    if args.pages:
        print(f"  (Limited to first {args.pages} pages)")

    extracted = extract_from_document(
        str(input_path),
        doc_name,
        page_limit=args.pages,
        doc_context=args.doc_context,
    )
    entities = extracted["entities"]
    relationships = extracted["relationships"]

    # ------------------------------------------------------------------
    # 5. Upsert entities — each linked to ALL chunks of its source page
    # ------------------------------------------------------------------
    print(f"\nUpserting {len(entities)} entities (with :MENTIONED_IN edges to chunks)...")
    missing_pages = 0
    for i, ent in enumerate(entities):
        page = ent.get("page_number", 0)
        chunk_ids = page_to_chunk_ids.get(page, [])
        if not chunk_ids:
            # Entity from a page that has no chunks in Qdrant
            # (rare: would mean entity extractor saw text the chunker didn't)
            missing_pages += 1
        store.upsert_entity(ent, chunk_ids=chunk_ids)
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(entities)} entities pushed")
    print(f"  {len(entities)}/{len(entities)} entities pushed [done]")
    if missing_pages > 0:
        print(f"  WARNING: {missing_pages} entities had no matching chunks for their page "
              "(entity stored without :MENTIONED_IN edges)")

    # ------------------------------------------------------------------
    # 6. Upsert relationships
    # ------------------------------------------------------------------
    print(f"\nUpserting {len(relationships)} relationships...")
    for i, rel in enumerate(relationships):
        store.upsert_relationship(rel)
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(relationships)} relationships pushed")
    print(f"  {len(relationships)}/{len(relationships)} relationships pushed [done]")

    # ------------------------------------------------------------------
    # Final stats
    # ------------------------------------------------------------------
    final_stats = store.get_stats()
    print(f"\n{'='*60}")
    print("Graph RAG ingestion complete!")
    print(f"  Documents     : {final_stats['documents']}")
    print(f"  Chunks        : {final_stats['chunks']}")
    print(f"  Mentions      : {final_stats['mentions']}")
    print(f"  Entities      : {final_stats['entities']}")
    print(f"  Relationships : {final_stats['relationships']}")
    print(f"{'='*60}")
    print("\nYou can now run: python ask_graph.py")

    store.close()


if __name__ == "__main__":
    main()
