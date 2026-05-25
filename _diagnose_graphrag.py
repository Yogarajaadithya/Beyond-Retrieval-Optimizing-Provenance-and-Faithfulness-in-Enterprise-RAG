"""
_diagnose_graphrag.py (throwaway)

Diagnostic to determine WHY Graph RAG fails on the pilot questions about
ICOI, institutional data, etc. Hypothesis: keyword brittleness +
Faculty-Handbook dominance, NOT missing entities.

Tests 4 things:
  1. Do the relevant entities actually exist in Neo4j? (extraction quality)
  2. Per-doc entity counts (is FH drowning out the smaller docs?)
  3. Substring-match results for "committee" and "institutional" — what
     does Graph RAG's keyword retrieval actually surface?
  4. Doc 6 (ICOI) and Doc 9 (Data Privacy) entities specifically present?

Read-only. Safe to run.
"""

import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
)
db = os.getenv("NEO4J_DATABASE")


def run(label, cypher, params=None):
    print(f"\n{'=' * 72}\n{label}\n{'=' * 72}")
    print(f"Cypher: {cypher.strip()[:120]}{'...' if len(cypher.strip()) > 120 else ''}")
    print("-" * 72)
    with driver.session(database=db) as s:
        rows = list(s.run(cypher, params or {}))
        if not rows:
            print("  (no rows)")
            return
        for r in rows:
            print(f"  {dict(r)}")


# ---------------------------------------------------------------------------
# 1. Per-doc entity counts (verify each doc has its entities and check dominance)
# ---------------------------------------------------------------------------
run("Q1. Entities per document (sorted; dominance check)", """
MATCH (e:Entity)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
RETURN d.doc_name AS doc, count(DISTINCT e) AS entities, count(DISTINCT c) AS chunks
ORDER BY entities DESC
""")

# ---------------------------------------------------------------------------
# 2. Does the ICOI Committee entity exist?
# ---------------------------------------------------------------------------
run("Q2. Does 'ICOI Committee' / 'Institutional Conflict of Interest Committee' exist?", """
MATCH (e:Entity)
WHERE toLower(e.name) CONTAINS 'icoi'
   OR toLower(e.name) CONTAINS 'institutional conflict of interest committee'
RETURN e.name AS name, e.type AS type
LIMIT 20
""")

# ---------------------------------------------------------------------------
# 3. Does 'institutional data' exist as an entity?
# ---------------------------------------------------------------------------
run("Q3. Does 'institutional data' exist as an entity?", """
MATCH (e:Entity)
WHERE toLower(e.name) CONTAINS 'institutional data'
RETURN e.name AS name, e.type AS type
LIMIT 20
""")

# ---------------------------------------------------------------------------
# 4. SIMULATE the brittle keyword retrieval Graph RAG actually does:
#    substring match on 'committee' — what does it find?
# ---------------------------------------------------------------------------
run("Q4. Top-25 entities matching 'committee' (substring) — what wins the keyword race?", """
MATCH (e:Entity)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
WHERE toLower(e.name) CONTAINS 'committee'
RETURN e.name AS name, e.type AS type, d.doc_name AS doc
LIMIT 25
""")

# ---------------------------------------------------------------------------
# 5. Same for 'institutional'
# ---------------------------------------------------------------------------
run("Q5. Top-25 entities matching 'institutional' (substring) — distribution by doc", """
MATCH (e:Entity)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
WHERE toLower(e.name) CONTAINS 'institutional'
RETURN e.name AS name, e.type AS type, d.doc_name AS doc
LIMIT 25
""")

# ---------------------------------------------------------------------------
# 6. Doc 6 (ICOI policy) entities — confirm extraction worked
# ---------------------------------------------------------------------------
run("Q6. Doc 6 (Institutional COI) — sample of extracted entities", """
MATCH (e:Entity)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
WHERE d.doc_name CONTAINS 'Institutional Conflicts of Interest'
RETURN DISTINCT e.name AS name, e.type AS type
LIMIT 30
""")

# ---------------------------------------------------------------------------
# 7. Doc 9 (Data Privacy SPG 601.12) entities
# ---------------------------------------------------------------------------
run("Q7. Doc 9 (Data Privacy SPG 601.12) — sample of extracted entities", """
MATCH (e:Entity)-[:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
WHERE d.doc_name CONTAINS 'SPG 601.12'
RETURN DISTINCT e.name AS name, e.type AS type
LIMIT 30
""")

driver.close()
print("\nDone.")
