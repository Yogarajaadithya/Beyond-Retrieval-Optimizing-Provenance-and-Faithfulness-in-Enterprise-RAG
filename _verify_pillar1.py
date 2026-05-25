"""
_verify_pillar1.py (throwaway)

Verify Pillar 1 (Lucene BM25 retrieval) is working:
  1. Trigger _setup_schema (creates fulltext indexes on existing graph)
  2. Confirm the two new indexes exist
  3. Run BM25 queries on the SAME failing keywords as the 2026-05-20 diagnostic
     — expectation: ICOI Committee + institutional data NOW appear in top-K
     across multiple docs (not 100% Faculty Handbook as before)
"""

import os
from dotenv import load_dotenv
from neo4j import GraphDatabase
from src.graph_rag.graph_store import GraphStore

load_dotenv()


# ---------------------------------------------------------------------------
# 1. Instantiate GraphStore — _setup_schema creates the fulltext indexes
# ---------------------------------------------------------------------------
print("=" * 72)
print("Step 1 — Trigger _setup_schema (creates fulltext indexes if missing)")
print("=" * 72)
store = GraphStore()
print("  GraphStore instantiated; fulltext indexes ensured.")

# ---------------------------------------------------------------------------
# 2. Confirm the two fulltext indexes exist
# ---------------------------------------------------------------------------
print()
print("=" * 72)
print("Step 2 — Verify fulltext indexes exist")
print("=" * 72)
with store.driver.session(database=store.database) as s:
    rows = list(s.run("SHOW INDEXES WHERE type = 'FULLTEXT'"))
    for r in rows:
        d = dict(r)
        print(f"  {d.get('name')}: {d.get('state')} on {d.get('labelsOrTypes')} -> {d.get('properties')}")
    if not any(dict(r).get('name') == 'entity_name_ft' for r in rows):
        print("  ❌ entity_name_ft NOT found")
    if not any(dict(r).get('name') == 'chunk_text_ft' for r in rows):
        print("  ❌ chunk_text_ft NOT found")

# ---------------------------------------------------------------------------
# 3. Run BM25 on the SAME failing keywords as the 2026-05-20 diagnostic
#    Before fix: top-25 for 'committee' was 100% Faculty Handbook
#    Before fix: top-25 for 'institutional' was 100% Faculty Handbook
# ---------------------------------------------------------------------------
print()
print("=" * 72)
print("Step 3 — BM25 top-10 for 'committee' (was 100% FH before fix)")
print("=" * 72)
with store.driver.session(database=store.database) as s:
    rows = list(s.run("""
        CALL db.index.fulltext.queryNodes("entity_name_ft", $q)
        YIELD node AS e, score
        OPTIONAL MATCH (e)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(d:Document)
        WITH e, score, collect(DISTINCT d.doc_name)[0] AS doc
        RETURN e.name AS name, e.type AS type, doc, score
        ORDER BY score DESC
        LIMIT 10
    """, q="committee"))
    for i, r in enumerate(rows, 1):
        d = dict(r)
        doc_short = (d.get('doc') or '?')[:40]
        print(f"  {i:>2}. [{d['score']:.2f}] {d['name'][:55]:<55} | {d['type']:<12} | {doc_short}")

print()
print("=" * 72)
print("Step 4 — BM25 top-10 for 'institutional' (was 100% FH before fix)")
print("=" * 72)
with store.driver.session(database=store.database) as s:
    rows = list(s.run("""
        CALL db.index.fulltext.queryNodes("entity_name_ft", $q)
        YIELD node AS e, score
        OPTIONAL MATCH (e)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(d:Document)
        WITH e, score, collect(DISTINCT d.doc_name)[0] AS doc
        RETURN e.name AS name, e.type AS type, doc, score
        ORDER BY score DESC
        LIMIT 10
    """, q="institutional"))
    for i, r in enumerate(rows, 1):
        d = dict(r)
        doc_short = (d.get('doc') or '?')[:40]
        print(f"  {i:>2}. [{d['score']:.2f}] {d['name'][:55]:<55} | {d['type']:<12} | {doc_short}")

# ---------------------------------------------------------------------------
# 5. End-to-end Q-3.2 keyword set (the pilot question that failed completely)
#    Question: "Which committee makes ICOI recommendations, and to whom?"
# ---------------------------------------------------------------------------
print()
print("=" * 72)
print("Step 5 — BM25 on Q-3.2 keywords: 'committee makes ICOI recommendations'")
print("           (expected: ICOI Committee in top results)")
print("=" * 72)
with store.driver.session(database=store.database) as s:
    rows = list(s.run("""
        CALL db.index.fulltext.queryNodes("entity_name_ft", $q)
        YIELD node AS e, score
        OPTIONAL MATCH (e)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(d:Document)
        WITH e, score, collect(DISTINCT d.doc_name)[0] AS doc
        RETURN e.name AS name, e.type AS type, doc, score
        ORDER BY score DESC
        LIMIT 10
    """, q="committee ICOI recommendations"))
    for i, r in enumerate(rows, 1):
        d = dict(r)
        doc_short = (d.get('doc') or '?')[:40]
        print(f"  {i:>2}. [{d['score']:.2f}] {d['name'][:55]:<55} | {d['type']:<12} | {doc_short}")

# ---------------------------------------------------------------------------
# 6. End-to-end Q-5.2 keyword set: "institutional data defined"
# ---------------------------------------------------------------------------
print()
print("=" * 72)
print("Step 6 — BM25 on Q-5.2 keywords: 'institutional data defined'")
print("           (expected: 'institutional data' + SPG 601.12 entities)")
print("=" * 72)
with store.driver.session(database=store.database) as s:
    rows = list(s.run("""
        CALL db.index.fulltext.queryNodes("entity_name_ft", $q)
        YIELD node AS e, score
        OPTIONAL MATCH (e)-[:MENTIONED_IN]->(:Chunk)-[:PART_OF]->(d:Document)
        WITH e, score, collect(DISTINCT d.doc_name)[0] AS doc
        RETURN e.name AS name, e.type AS type, doc, score
        ORDER BY score DESC
        LIMIT 10
    """, q="institutional data defined"))
    for i, r in enumerate(rows, 1):
        d = dict(r)
        doc_short = (d.get('doc') or '?')[:40]
        print(f"  {i:>2}. [{d['score']:.2f}] {d['name'][:55]:<55} | {d['type']:<12} | {doc_short}")

# ---------------------------------------------------------------------------
# 7. End-to-end via the actual GraphStore.search_by_keywords method
#    (uses the new BM25 implementation; verifies the interface still works)
# ---------------------------------------------------------------------------
print()
print("=" * 72)
print("Step 7 — Full search_by_keywords pipeline on Q-3.2 keywords")
print("=" * 72)
results = store.search_by_keywords(
    keywords=["committee", "ICOI", "recommendations"],
    top_k=5,
)
for i, r in enumerate(results, 1):
    ent = r["entity"]
    score = r.get("bm25_score", 0)
    n_mentions = len(r["mentions"])
    n_rels = len(r["relationships"])
    docs = sorted(set(m.get("doc_name", "?") for m in r["mentions"]))
    print(f"  {i}. [{score:.2f}] {ent['name'][:50]:<50} | mentions={n_mentions} rels={n_rels}")
    for d in docs[:3]:
        print(f"       in: {d[:65]}")

store.close()
print("\nDone.")
