"""
ingest_graph.py — One-shot ingestion script for Graph RAG.
Reads a LlamaParse JSON file, extracts entities + relationships using GPT-5.4,
and populates the Neo4j knowledge graph with full provenance metadata.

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
import json
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from src.graph_rag.entity_extractor import extract_from_document
from src.graph_rag.graph_store import GraphStore

DEFAULT_INPUT = "data/documents/Doc_1/Faculty Handbook.json"


def _doc_already_ingested(store: GraphStore, doc_name: str) -> int:
    """Return entity count for the given doc_name (0 if not yet ingested)."""
    with store.driver.session(database=store.database) as session:
        result = session.run(
            "MATCH (e:Entity {doc_name: $doc_name}) RETURN count(e) AS c",
            doc_name=doc_name,
        )
        return result.single()["c"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a document into the Neo4j knowledge graph")
    parser.add_argument("--input", type=str, default=DEFAULT_INPUT, help="Path to LlamaParse JSON")
    parser.add_argument("--doc-name", type=str, default=None,
                        help="Doc identifier stored on every entity/relationship (default: input filename stem)")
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

    # Connect to Neo4j
    print(f"Connecting to Neo4j (database from .env: {os.getenv('NEO4J_DATABASE', 'neo4j')})...")
    store = GraphStore()
    stats = store.get_stats()
    print(f"Current graph: {stats['entities']} entities, {stats['relationships']} relationships")

    if args.clear:
        print("Clearing existing graph...")
        store.clear()
        print("Graph cleared.")
        stats = store.get_stats()

    # Idempotency check — refuse to re-ingest a doc that's already in the graph
    already = _doc_already_ingested(store, doc_name)
    if already > 0 and not args.force:
        print(f"\nERROR: doc_name={doc_name!r} already has {already} entities in this database.")
        print("Use --force to re-ingest (will create duplicates due to MERGE semantics), or --clear to wipe everything.")
        store.close()
        sys.exit(1)
    if already > 0 and args.force:
        print(f"WARNING: --force in use; doc_name={doc_name!r} already has {already} entities. Proceeding anyway.")

    if stats["entities"] > 0 and not args.clear and not args.yes:
        print(f"\nGraph already has {stats['entities']} entities (other docs).")
        resp = input("Add more (a), clear and re-ingest (r), or quit (q)? ").strip().lower()
        if resp == "q":
            store.close()
            return
        elif resp == "r":
            store.clear()
            print("Graph cleared.")

    # Extract entities and relationships using GPT-5.4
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

    # Push entities to Neo4j
    print(f"\nPushing {len(entities)} entities to Neo4j...")
    for i, ent in enumerate(entities):
        store.upsert_entity(ent)
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(entities)} entities pushed")
    print(f"  {len(entities)}/{len(entities)} entities pushed [done]")

    # Push relationships to Neo4j
    print(f"\nPushing {len(relationships)} relationships to Neo4j...")
    for i, rel in enumerate(relationships):
        store.upsert_relationship(rel)
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(relationships)} relationships pushed")
    print(f"  {len(relationships)}/{len(relationships)} relationships pushed [done]")

    # Final stats
    final_stats = store.get_stats()
    print(f"\n{'='*50}")
    print(f"Graph RAG ingestion complete!")
    print(f"  Entities in Neo4j : {final_stats['entities']}")
    print(f"  Relationships     : {final_stats['relationships']}")
    print(f"{'='*50}")
    print("\nYou can now run: python ask_graph.py")

    store.close()


if __name__ == "__main__":
    main()
