"""
_tag_chunks_pillar52.py (throwaway, one-time)

Pillar 5.2 — tag every existing :Chunk node in thesis-mdv2 with two boolean
properties:
  - has_deadline: chunk text contains a temporal-obligation pattern
                  (e.g. "within 24 hours", "no later than", "immediately")
  - has_modal:    chunk text contains an obligation/prohibition modal
                  (e.g. "must", "shall", "required", "prohibited", "may not")

These tags let Pillar 5.3 (question-class boosting in graph_retriever.py)
trigger a parallel chunk-direct retrieval channel for questions whose answers
live in chunk prose rather than entity names — partially addressing the
F3 body-text-rule limitation documented in
  mdfiles/01-concepts/Graph-RAG-Keyword-Brittleness.md
"""

import os
import re
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()


# --------------------------------------------------------------------------
# Regex patterns
# --------------------------------------------------------------------------

DEADLINE_PATTERN = re.compile(
    r"\b("
    r"\d+\s*(hours?|days?|business\s+days?|weeks?|months?|years?)"
    r"|within\s+\d+"
    r"|immediately"
    r"|promptly"
    r"|no\s+later\s+than"
    r"|prior\s+to"
    r"|by\s+the\s+end\s+of"
    r"|as\s+soon\s+as\s+possible"
    r"|without\s+delay"
    r")\b",
    re.IGNORECASE,
)

MODAL_PATTERN = re.compile(
    r"\b("
    r"must"
    r"|shall"
    r"|required\s+to"
    r"|is\s+required"
    r"|are\s+required"
    r"|prohibited"
    r"|may\s+not"
    r"|shall\s+not"
    r"|must\s+not"
    r"|is\s+responsible\s+for"
    r"|are\s+responsible\s+for"
    r")\b",
    re.IGNORECASE,
)


def main():
    uri = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
    user = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "")
    database = os.getenv("NEO4J_DATABASE", "neo4j")

    print(f"Connecting to {uri} / database={database}")
    driver = GraphDatabase.driver(uri, auth=(user, password))

    with driver.session(database=database) as session:
        records = list(session.run(
            "MATCH (c:Chunk) RETURN c.chunk_id AS chunk_id, c.text AS text"
        ))
        print(f"Loaded {len(records)} chunks from Neo4j")

        n_deadline = 0
        n_modal = 0
        n_both = 0

        batch: list[dict] = []
        sample_deadline: list[str] = []
        sample_modal: list[str] = []

        for r in records:
            chunk_id = r["chunk_id"]
            text = r["text"] or ""
            has_d = bool(DEADLINE_PATTERN.search(text))
            has_m = bool(MODAL_PATTERN.search(text))

            if has_d:
                n_deadline += 1
                if len(sample_deadline) < 3:
                    sample_deadline.append(text[:200])
            if has_m:
                n_modal += 1
                if len(sample_modal) < 3:
                    sample_modal.append(text[:200])
            if has_d and has_m:
                n_both += 1

            batch.append({"chunk_id": chunk_id, "has_deadline": has_d, "has_modal": has_m})

            if len(batch) >= 100:
                session.run(
                    """
                    UNWIND $batch AS row
                    MATCH (c:Chunk {chunk_id: row.chunk_id})
                    SET c.has_deadline = row.has_deadline,
                        c.has_modal    = row.has_modal
                    """,
                    batch=batch,
                )
                batch = []

        if batch:
            session.run(
                """
                UNWIND $batch AS row
                MATCH (c:Chunk {chunk_id: row.chunk_id})
                SET c.has_deadline = row.has_deadline,
                    c.has_modal    = row.has_modal
                """,
                batch=batch,
            )

        # Verify with a recount via Cypher (sanity check)
        verify = session.run(
            """
            MATCH (c:Chunk)
            RETURN
              count(c) AS total,
              sum(CASE WHEN c.has_deadline = true THEN 1 ELSE 0 END) AS d,
              sum(CASE WHEN c.has_modal    = true THEN 1 ELSE 0 END) AS m,
              sum(CASE WHEN c.has_deadline = true AND c.has_modal = true THEN 1 ELSE 0 END) AS both
            """
        ).single()

        print()
        print("Python-side counts:")
        print(f"  has_deadline=True : {n_deadline}")
        print(f"  has_modal=True    : {n_modal}")
        print(f"  both tags         : {n_both}")
        print()
        print("Neo4j-side verification:")
        print(f"  total chunks      : {verify['total']}")
        print(f"  has_deadline=True : {verify['d']}")
        print(f"  has_modal=True    : {verify['m']}")
        print(f"  both tags         : {verify['both']}")
        print()

        if sample_deadline:
            print("Sample has_deadline chunks (first 200 chars each):")
            for i, s in enumerate(sample_deadline, 1):
                print(f"  [{i}] {s}")
            print()
        if sample_modal:
            print("Sample has_modal chunks (first 200 chars each):")
            for i, s in enumerate(sample_modal, 1):
                print(f"  [{i}] {s}")

    driver.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
