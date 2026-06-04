"""
graph_store.py — Neo4j operations for Graph RAG.

Schema (lexical-graph layered, post-2026-05-14 rework — see upgrade.md §13):

    (:Document {doc_name})
           ↑ :PART_OF
    (:Chunk {chunk_id, page_number, section, section_level,
             char_start, char_end, text, strategy})
           ↑ :MENTIONED_IN {text_span}
    (:Entity {name, type})
           ←─ [:RELATES_TO {relation, doc_name, page_number,
                            section, text_span}] ─→ (:Entity)

Per-mention provenance lives on the :MENTIONED_IN edge to a :Chunk node.
Entity node holds only canonical identity (name, type).
"""

import os
from typing import Any
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()


class GraphStore:
    """Handles all Neo4j operations: schema setup, upsert, and retrieval."""

    def __init__(self) -> None:
        uri = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
        username = os.getenv("NEO4J_USERNAME", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "")
        self.database = os.getenv("NEO4J_DATABASE", "neo4j")

        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self._setup_schema()

    def _setup_schema(self) -> None:
        """Create indexes and constraints for performance."""
        with self.driver.session(database=self.database) as session:
            # Entity: globally unique by name
            session.run(
                "CREATE CONSTRAINT entity_name IF NOT EXISTS "
                "FOR (e:Entity) REQUIRE e.name IS UNIQUE"
            )
            session.run(
                "CREATE INDEX entity_type IF NOT EXISTS "
                "FOR (e:Entity) ON (e.type)"
            )
            # Document: unique by doc_name
            session.run(
                "CREATE CONSTRAINT document_name IF NOT EXISTS "
                "FOR (d:Document) REQUIRE d.doc_name IS UNIQUE"
            )
            # Chunk: unique by chunk_id (the same UUID stored in Qdrant payload)
            session.run(
                "CREATE CONSTRAINT chunk_id IF NOT EXISTS "
                "FOR (c:Chunk) REQUIRE c.chunk_id IS UNIQUE"
            )
            # Useful indexes for chunk lookups
            session.run(
                "CREATE INDEX chunk_page IF NOT EXISTS "
                "FOR (c:Chunk) ON (c.page_number)"
            )
            # Lucene full-text indexes for BM25 keyword retrieval (Pillar 1,
            # added 2026-05-25 per Round-3 Graph-RAG research). Replaces the
            # substring-CONTAINS pattern in search_by_keywords. Apache Lucene's
            # BM25 IDF formula automatically downweights terms appearing in
            # >50% of indexed values — exactly the fix for Graph-RAG-Keyword-
            # Brittleness at a corpus where one document is 60% of all entities.
            session.run(
                "CREATE FULLTEXT INDEX entity_name_ft IF NOT EXISTS "
                "FOR (e:Entity) ON EACH [e.name]"
            )
            session.run(
                "CREATE FULLTEXT INDEX chunk_text_ft IF NOT EXISTS "
                "FOR (c:Chunk) ON EACH [c.text]"
            )

    # ------------------------------------------------------------------
    # Document + Chunk upserts
    # ------------------------------------------------------------------

    def upsert_document(self, doc_name: str, **metadata: Any) -> None:
        """Create or merge a Document node."""
        with self.driver.session(database=self.database) as session:
            session.run(
                "MERGE (d:Document {doc_name: $doc_name})",
                doc_name=doc_name,
            )

    def upsert_chunk(
        self,
        chunk_id: str,
        doc_name: str,
        page_number: int,
        section: str,
        section_level: int,
        char_start: int,
        char_end: int,
        text: str,
        strategy: str = "",
    ) -> None:
        """
        Create or merge a Chunk node + PART_OF edge to its Document.
        Document must already exist (call upsert_document first).
        """
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MERGE (c:Chunk {chunk_id: $chunk_id})
                ON CREATE SET
                    c.page_number   = $page_number,
                    c.section       = $section,
                    c.section_level = $section_level,
                    c.char_start    = $char_start,
                    c.char_end      = $char_end,
                    c.text          = $text,
                    c.strategy      = $strategy
                WITH c
                MATCH (d:Document {doc_name: $doc_name})
                MERGE (c)-[:PART_OF]->(d)
                """,
                chunk_id=chunk_id,
                doc_name=doc_name,
                page_number=page_number,
                section=section,
                section_level=section_level,
                char_start=char_start,
                char_end=char_end,
                text=text,
                strategy=strategy,
            )

    # ------------------------------------------------------------------
    # Entity + Relationship upserts
    # ------------------------------------------------------------------

    def upsert_entity(self, entity: dict[str, Any], chunk_ids: list[str]) -> None:
        """
        Upsert an entity and link it to all chunks where it appears via :MENTIONED_IN.

        Entity node holds only canonical identity (name, type).
        Per-mention provenance (which chunk, optionally text_span) lives on the edge.

        Args:
            entity: {name, type, text_span} — text_span is the verbatim quote
                    GPT-5.4 extracted as the entity's anchor
            chunk_ids: list of Chunk IDs where this entity is mentioned
                       (typically all chunks of the page where it was extracted)

        The :MENTIONED_IN edge is idempotent: re-running with the same
        (entity, chunk) pair won't create duplicate edges.
        """
        if not chunk_ids:
            # No chunks to link — still upsert the entity so RELATES_TO edges work
            with self.driver.session(database=self.database) as session:
                session.run(
                    """
                    MERGE (e:Entity {name: $name})
                    ON CREATE SET e.type = $type
                    ON MATCH SET e.type = $type
                    """,
                    name=entity["name"],
                    type=entity.get("type", "Unknown"),
                )
            return

        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MERGE (e:Entity {name: $name})
                ON CREATE SET e.type = $type
                ON MATCH SET e.type = $type
                WITH e
                UNWIND $chunk_ids AS cid
                MATCH (c:Chunk {chunk_id: cid})
                MERGE (e)-[m:MENTIONED_IN]->(c)
                ON CREATE SET m.text_span = $text_span
                """,
                name=entity["name"],
                type=entity.get("type", "Unknown"),
                text_span=entity.get("text_span", ""),
                chunk_ids=chunk_ids,
            )

    def upsert_relationship(self, rel: dict[str, Any]) -> None:
        """
        Create or merge a relationship between two entities.

        MERGE key extended with doc_name so the same (source, target, relation)
        from different documents creates separate edges. Within a single doc,
        repeat occurrences merge into the first edge (only the first page is kept).

        rel: {source, target, relation, doc_name, page_number, section, text_span}
        """
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MERGE (a:Entity {name: $source})
                MERGE (b:Entity {name: $target})
                MERGE (a)-[r:RELATES_TO {relation: $relation, doc_name: $doc_name}]->(b)
                ON CREATE SET
                    r.page_number = $page_number,
                    r.section     = $section,
                    r.text_span   = $text_span
                """,
                source=rel["source"],
                target=rel["target"],
                relation=rel["relation"],
                doc_name=rel.get("doc_name", ""),
                page_number=rel.get("page_number", 0),
                section=rel.get("section", ""),
                text_span=rel.get("text_span", ""),
            )

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    def search_by_keywords(self, keywords: list[str], top_k: int = 5) -> list[dict]:
        """
        Find entities matching keywords using Neo4j's Lucene full-text index
        with BM25 scoring (Pillar 1 of the Round-3 Graph-RAG architecture spec).

        Replaces the prior substring `CONTAINS` pattern that suffered from
        retrieval-rank degeneration under one-dominant-doc conditions
        (see [[Graph-RAG-Keyword-Brittleness]]). BM25's IDF automatically
        downweights terms appearing in many entities (e.g., "committee",
        "institutional", "policy" in the Faculty Handbook), so the relevant
        entities from smaller docs now appear in the top-K.

        Args:
            keywords: list of cleaned keyword tokens from the question
                      (already stopword-stripped, alpha-only — see
                       _extract_keywords in graph_retriever.py)
            top_k:    maximum number of entity records to return

        Implementation:
            - Joins keywords as space-separated tokens (Lucene default = OR
              with BM25 scoring; entities matching MORE rare keywords rank
              higher).
            - Calls db.index.fulltext.queryNodes("entity_name_ft", ...) which
              must already exist (created by _setup_schema).
            - Pulls a candidate pool of top_k*3 by score, then 1-hop expands
              to mentions + relationships, ordered by BM25 score.

        Returns:
            list of dicts with shape:
              {"entity": {"name", "type"},
               "mentions": [{chunk_id, doc_name, page_number, section, text,
                             text_span}, ...],
               "relationships": [{relation, other, doc_name, page_number,
                                  text_span}, ...]}
            Sorted by BM25 score descending. Same return shape as the
            pre-2026-05-25 substring version so graph_retriever.py needs no
            changes.
        """
        # Build a Lucene query from the keyword tokens. Lucene's default
        # operator is OR — entities matching more rare keywords get higher
        # BM25 scores, which is exactly what F1/F2 mitigation needs.
        # Keywords are already alpha-only from _extract_keywords, so no
        # Lucene-special-character escaping required.
        lucene_query = " ".join(k for k in keywords if k.strip())
        if not lucene_query.strip():
            return []

        with self.driver.session(database=self.database) as session:
            records = session.run(
                """
                CALL db.index.fulltext.queryNodes("entity_name_ft", $luceneQuery)
                YIELD node AS e, score
                WITH e, score
                ORDER BY score DESC
                LIMIT $candidate_pool
                OPTIONAL MATCH (e)-[m:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
                WITH e, score, COLLECT(DISTINCT {
                    chunk_id:    c.chunk_id,
                    doc_name:    d.doc_name,
                    page_number: c.page_number,
                    section:     c.section,
                    text:        c.text,
                    text_span:   m.text_span
                }) AS mentions
                OPTIONAL MATCH (e)-[r:RELATES_TO]-(other:Entity)
                WITH e, score, mentions, COLLECT(DISTINCT {
                    relation:    r.relation,
                    other:       other.name,
                    doc_name:    r.doc_name,
                    page_number: r.page_number,
                    text_span:   r.text_span
                }) AS relationships
                RETURN e.name AS name, e.type AS type,
                       score AS bm25_score,
                       mentions, relationships
                ORDER BY bm25_score DESC
                LIMIT $top_k
                """,
                luceneQuery=lucene_query,
                candidate_pool=top_k * 3,
                top_k=top_k,
            )

            results: list[dict] = []
            for record in records:
                # Filter out null entries from COLLECT(DISTINCT ...) when there
                # are no MENTIONED_IN / RELATES_TO matches for this entity.
                mentions = [
                    m for m in record["mentions"]
                    if m.get("chunk_id") is not None
                ]
                relationships = [
                    r for r in record["relationships"]
                    if r.get("relation") is not None
                ]
                results.append({
                    "entity": {
                        "name": record["name"],
                        "type": record["type"],
                    },
                    "mentions":      mentions,
                    "relationships": relationships,
                    "bm25_score":    record["bm25_score"],
                })

            return results

    # ------------------------------------------------------------------
    # Pillar 4 — Personalized PageRank (GDS)
    # ------------------------------------------------------------------

    PPR_PROJECTION_NAME = "pillar4_entity_graph"

    def _ensure_ppr_projection(self) -> None:
        """
        Lazily project the Entity-RELATES_TO subgraph into GDS memory for
        Pillar 4 Personalized PageRank. Idempotent: checks existence first.

        Projection shape:
          - Nodes: every (:Entity) (6381 in thesis-mdv2 as of 2026-05-25)
          - Edges: every [:RELATES_TO] treated UNDIRECTED (PPR's random walk
                   should propagate "evidence" both ways along a relation —
                   "A supersedes B" should make B relevant when A is the seed)

        Projection survives across queries within a Python process. To rebuild
        after re-ingest, call `drop_ppr_projection()`.
        """
        with self.driver.session(database=self.database) as session:
            exists = session.run(
                "CALL gds.graph.exists($name) YIELD exists",
                name=self.PPR_PROJECTION_NAME,
            ).single()["exists"]
            if exists:
                return
            session.run(
                """
                CALL gds.graph.project(
                    $name,
                    'Entity',
                    {RELATES_TO: {orientation: 'UNDIRECTED'}}
                )
                """,
                name=self.PPR_PROJECTION_NAME,
            )

    def drop_ppr_projection(self) -> None:
        """Drop the in-memory GDS projection. Call after re-ingest or schema change."""
        with self.driver.session(database=self.database) as session:
            session.run(
                "CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName",
                name=self.PPR_PROJECTION_NAME,
            )

    def search_by_ppr(
        self,
        seed_entity_names: list[str],
        top_k: int = 10,
        damping_factor: float = 0.85,
        max_iterations: int = 20,
    ) -> list[dict]:
        """
        Personalized PageRank seeded on the given entity names.

        Pillar 4 (added 2026-05-25 per Round-3 Graph-RAG research spec).
        Complements Pillar 1's BM25 by promoting entities that are
        well-connected in the :RELATES_TO graph to the BM25 seeds — captures
        relational structure that pure keyword scoring misses (e.g., "VPRI"
        seeded on a query about appeals will surface "ICOI Committee" via
        the RELATES_TO edge even if "appeal" doesn't match its name).

        Args:
            seed_entity_names: BM25 top-K entity names that anchor the
                               personalization vector
            top_k:             number of entities to return (PPR-score ordered)
            damping_factor:    standard PageRank damping (0.85 is canonical)
            max_iterations:    convergence cap

        Returns:
            Same shape as search_by_keywords: list of dicts with
            {entity, mentions, relationships, ppr_score} sorted by PPR descending.
            Entities matching no seed (zero PPR score) are filtered out.
        """
        if not seed_entity_names:
            return []

        self._ensure_ppr_projection()

        with self.driver.session(database=self.database) as session:
            records = session.run(
                """
                MATCH (seed:Entity) WHERE seed.name IN $seedNames
                WITH collect(seed) AS seeds
                CALL gds.pageRank.stream(
                    $name,
                    {
                        sourceNodes:    seeds,
                        dampingFactor:  $damping,
                        maxIterations:  $maxIter
                    }
                )
                YIELD nodeId, score
                WITH gds.util.asNode(nodeId) AS e, score
                WHERE score > 0 AND e:Entity
                ORDER BY score DESC
                LIMIT $top_k
                OPTIONAL MATCH (e)-[m:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
                WITH e, score, COLLECT(DISTINCT {
                    chunk_id:    c.chunk_id,
                    doc_name:    d.doc_name,
                    page_number: c.page_number,
                    section:     c.section,
                    text:        c.text,
                    text_span:   m.text_span
                }) AS mentions
                OPTIONAL MATCH (e)-[r:RELATES_TO]-(other:Entity)
                WITH e, score, mentions, COLLECT(DISTINCT {
                    relation:    r.relation,
                    other:       other.name,
                    doc_name:    r.doc_name,
                    page_number: r.page_number,
                    text_span:   r.text_span
                }) AS relationships
                RETURN e.name AS name, e.type AS type,
                       score AS ppr_score,
                       mentions, relationships
                """,
                seedNames=seed_entity_names,
                name=self.PPR_PROJECTION_NAME,
                damping=damping_factor,
                maxIter=max_iterations,
                top_k=top_k,
            )

            results: list[dict] = []
            for record in records:
                mentions = [
                    m for m in record["mentions"]
                    if m.get("chunk_id") is not None
                ]
                relationships = [
                    r for r in record["relationships"]
                    if r.get("relation") is not None
                ]
                results.append({
                    "entity":        {"name": record["name"], "type": record["type"]},
                    "mentions":      mentions,
                    "relationships": relationships,
                    "ppr_score":     record["ppr_score"],
                })
            return results

    # ------------------------------------------------------------------
    # Phase A (2026-06-02) — chunk-in-PPR (HippoRAG-2-style)
    # ------------------------------------------------------------------

    CHUNK_PPR_PROJECTION_NAME = "phaseA_entity_chunk_graph"

    def _ensure_chunk_ppr_projection(self) -> None:
        """
        Lazily project a HETEROGENEOUS Entity+Chunk subgraph into GDS memory
        for Phase A's chunk-in-PPR retrieval. Idempotent (checks existence).

        Projection shape (the key difference from the Pillar-4 entity-only
        projection):
          - Nodes: every (:Entity) AND every (:Chunk)
          - Edges: (:RELATES_TO) entity↔entity  +  (:MENTIONED_IN) entity↔chunk,
                   both UNDIRECTED.

        Why a separate, chunk-inclusive projection (HippoRAG-2 insight):
            Personalized PageRank seeded on the BM25 entities propagates mass
            along RELATES_TO to neighbour entities and then along MENTIONED_IN
            to the *chunks those entities appear in*. A prose chunk that
            matches NO entity name and NO query keyword can still surface if it
            sits close (structurally) to the query's seed entities. This is the
            recall fix for attribute-facts / rules that live in body text and
            were never extracted as entity triples — the dominant failure mode
            behind Graph RAG's 48/100 (see
            mdfiles/05-research/2026-06-01_graphrag-attribute-fact-fixes.md).

        Kept distinct from PPR_PROJECTION_NAME so Pillar 4's verified
        entity-only behaviour (Q-3.2, Q-7.2) is unchanged.
        """
        with self.driver.session(database=self.database) as session:
            exists = session.run(
                "CALL gds.graph.exists($name) YIELD exists",
                name=self.CHUNK_PPR_PROJECTION_NAME,
            ).single()["exists"]
            if exists:
                return
            session.run(
                """
                CALL gds.graph.project(
                    $name,
                    ['Entity', 'Chunk'],
                    {
                        RELATES_TO:   {orientation: 'UNDIRECTED'},
                        MENTIONED_IN: {orientation: 'UNDIRECTED'}
                    }
                )
                """,
                name=self.CHUNK_PPR_PROJECTION_NAME,
            )

    def drop_chunk_ppr_projection(self) -> None:
        """Drop the in-memory hetero GDS projection. Call after re-ingest."""
        with self.driver.session(database=self.database) as session:
            session.run(
                "CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName",
                name=self.CHUNK_PPR_PROJECTION_NAME,
            )

    def search_chunks_by_ppr(
        self,
        seed_entity_names: list[str],
        top_k: int = 10,
        damping_factor: float = 0.85,
        max_iterations: int = 20,
    ) -> list[dict]:
        """
        Personalized PageRank over the hetero Entity+Chunk graph, seeded on the
        BM25 top-K entity names, returning the highest-PPR :Chunk nodes.

        Phase A Tier 1 (2026-06-02). The structural-recall complement to the
        always-on chunk-direct BM25 path: BM25-on-chunk recovers chunks whose
        TEXT lexically matches the query; this recovers chunks that are
        structurally NEAR the query's entities even with zero keyword overlap.

        Returns:
            list of dicts:
              {chunk_id, doc_name, page_number, section, text,
               has_deadline, has_modal, ppr_score}
            Ordered by PPR score descending. Same chunk shape as
            search_chunks_by_keywords so the retriever treats both uniformly.
        """
        if not seed_entity_names:
            return []

        self._ensure_chunk_ppr_projection()

        with self.driver.session(database=self.database) as session:
            records = session.run(
                """
                MATCH (seed:Entity) WHERE seed.name IN $seedNames
                WITH collect(seed) AS seeds
                CALL gds.pageRank.stream(
                    $name,
                    {
                        sourceNodes:    seeds,
                        dampingFactor:  $damping,
                        maxIterations:  $maxIter
                    }
                )
                YIELD nodeId, score
                WITH gds.util.asNode(nodeId) AS c, score
                WHERE score > 0 AND c:Chunk
                ORDER BY score DESC
                LIMIT $top_k
                MATCH (c)-[:PART_OF]->(d:Document)
                RETURN c.chunk_id     AS chunk_id,
                       d.doc_name      AS doc_name,
                       c.page_number   AS page_number,
                       c.section       AS section,
                       c.text          AS text,
                       c.has_deadline  AS has_deadline,
                       c.has_modal     AS has_modal,
                       score           AS ppr_score
                """,
                seedNames=seed_entity_names,
                name=self.CHUNK_PPR_PROJECTION_NAME,
                damping=damping_factor,
                maxIter=max_iterations,
                top_k=top_k,
            )
            return [dict(r) for r in records]

    def search_chunks_by_keywords(
        self,
        keywords: list[str],
        top_k: int = 5,
        require_any_tag: list[str] | None = None,
    ) -> list[dict]:
        """
        BM25 search directly on chunk text via the chunk_text_ft fulltext index.
        Optional structural-tag filter (Pillar 5.2/5.3, added 2026-05-25).

        Why this parallel path exists:
            The entity-mediated path in search_by_keywords excels at
            relational/definitional queries where the answer is anchored on a
            named entity. It is *weak* on F3 body-text questions (deadlines,
            modal obligations) whose answers live in unnamed prose like
            "must report within 24 hours". Pillar 5.2 tags chunks carrying
            those structural patterns (has_deadline / has_modal); Pillar 5.3
            triggers this method as a parallel retrieval channel when the
            question class matches.

        Args:
            keywords:        alpha-only tokens (already extracted upstream)
            top_k:           max number of chunks to return
            require_any_tag: optional list like ["has_deadline", "has_modal"];
                             if set, only chunks where at least one of the
                             named boolean properties is True will match.

        Returns:
            list of dicts:
              {chunk_id, doc_name, page_number, section, text,
               has_deadline, has_modal, bm25_score}
            Ordered by BM25 score descending.
        """
        lucene_query = " ".join(k for k in keywords if k.strip())
        if not lucene_query.strip():
            return []

        tag_filter = ""
        if require_any_tag:
            clauses = [f"c.{tag} = true" for tag in require_any_tag]
            tag_filter = f"WHERE {' OR '.join(clauses)}"

        with self.driver.session(database=self.database) as session:
            records = session.run(
                f"""
                CALL db.index.fulltext.queryNodes("chunk_text_ft", $luceneQuery)
                YIELD node AS c, score
                {tag_filter}
                MATCH (c)-[:PART_OF]->(d:Document)
                RETURN c.chunk_id     AS chunk_id,
                       d.doc_name     AS doc_name,
                       c.page_number  AS page_number,
                       c.section      AS section,
                       c.text         AS text,
                       c.has_deadline AS has_deadline,
                       c.has_modal    AS has_modal,
                       score          AS bm25_score
                ORDER BY bm25_score DESC
                LIMIT $top_k
                """,
                luceneQuery=lucene_query,
                top_k=top_k,
            )
            return [dict(r) for r in records]

    def get_chunks_for_entity(self, entity_name: str, limit: int = 8) -> list[dict]:
        """
        Direct lookup: all chunks where this entity is mentioned, across all docs.
        Replaces the Qdrant chunk-by-page fallback from the pre-rework retrieval.
        """
        with self.driver.session(database=self.database) as session:
            records = session.run(
                """
                MATCH (e:Entity {name: $name})-[m:MENTIONED_IN]->(c:Chunk)-[:PART_OF]->(d:Document)
                RETURN c.chunk_id    AS chunk_id,
                       d.doc_name    AS doc_name,
                       c.page_number AS page_number,
                       c.section     AS section,
                       c.text        AS text,
                       m.text_span   AS text_span
                LIMIT $limit
                """,
                name=entity_name,
                limit=limit,
            )
            return [dict(r) for r in records]

    # ------------------------------------------------------------------
    # Stats / housekeeping
    # ------------------------------------------------------------------

    def get_stats(self) -> dict:
        """Return node and relationship counts across all layers."""
        with self.driver.session(database=self.database) as session:
            docs = session.run("MATCH (d:Document) RETURN count(d) AS c").single()["c"]
            chunks = session.run("MATCH (c:Chunk) RETURN count(c) AS c").single()["c"]
            mentions = session.run("MATCH ()-[m:MENTIONED_IN]->() RETURN count(m) AS c").single()["c"]
            entities = session.run("MATCH (e:Entity) RETURN count(e) AS c").single()["c"]
            relationships = session.run("MATCH ()-[r:RELATES_TO]->() RETURN count(r) AS c").single()["c"]
            return {
                "documents":     docs,
                "chunks":        chunks,
                "mentions":      mentions,
                "entities":      entities,
                "relationships": relationships,
            }

    def clear(self) -> None:
        """Delete all nodes and relationships (use with caution)."""
        with self.driver.session(database=self.database) as session:
            session.run("MATCH (n) DETACH DELETE n")

    def close(self) -> None:
        self.driver.close()
