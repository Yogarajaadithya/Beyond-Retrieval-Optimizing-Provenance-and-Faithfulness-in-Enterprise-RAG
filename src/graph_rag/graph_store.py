"""
graph_store.py — Neo4j operations for Graph RAG.
Creates entity nodes, relationship edges with full provenance metadata,
and provides query methods for graph traversal.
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
            session.run(
                "CREATE CONSTRAINT entity_name IF NOT EXISTS "
                "FOR (e:Entity) REQUIRE e.name IS UNIQUE"
            )
            session.run(
                "CREATE INDEX entity_type IF NOT EXISTS "
                "FOR (e:Entity) ON (e.type)"
            )

    def upsert_entity(self, entity: dict[str, Any]) -> None:
        """
        Create or merge an Entity node.
        entity: {name, type, doc_name, page_number, section, text_span}
        """
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MERGE (e:Entity {name: $name})
                ON CREATE SET
                    e.type = $type,
                    e.doc_name = $doc_name,
                    e.page_number = $page_number,
                    e.section = $section,
                    e.text_span = $text_span
                ON MATCH SET
                    e.type = $type
                """,
                name=entity["name"],
                type=entity["type"],
                doc_name=entity.get("doc_name", ""),
                page_number=entity.get("page_number", 0),
                section=entity.get("section", ""),
                text_span=entity.get("text_span", ""),
            )

    def upsert_relationship(self, rel: dict[str, Any]) -> None:
        """
        Create or merge a relationship between two entities.
        rel: {source, target, relation, doc_name, page_number, section, text_span}
        """
        with self.driver.session(database=self.database) as session:
            session.run(
                """
                MERGE (a:Entity {name: $source})
                MERGE (b:Entity {name: $target})
                MERGE (a)-[r:RELATES_TO {relation: $relation}]->(b)
                ON CREATE SET
                    r.doc_name = $doc_name,
                    r.page_number = $page_number,
                    r.section = $section,
                    r.text_span = $text_span
                """,
                source=rel["source"],
                target=rel["target"],
                relation=rel["relation"],
                doc_name=rel.get("doc_name", ""),
                page_number=rel.get("page_number", 0),
                section=rel.get("section", ""),
                text_span=rel.get("text_span", ""),
            )

    def search_by_keywords(self, keywords: list[str], top_k: int = 5) -> list[dict]:
        """
        Find entities matching keywords, return them with their relationships and provenance.
        """
        with self.driver.session(database=self.database) as session:
            results = []
            for keyword in keywords:
                records = session.run(
                    """
                    MATCH (e:Entity)
                    WHERE toLower(e.name) CONTAINS toLower($keyword)
                       OR toLower(e.text_span) CONTAINS toLower($keyword)
                    OPTIONAL MATCH (e)-[r:RELATES_TO]-(other:Entity)
                    RETURN e, r, other
                    LIMIT $top_k
                    """,
                    keyword=keyword,
                    top_k=top_k,
                )
                for record in records:
                    node = record["e"]
                    rel = record["r"]
                    other = record["other"]

                    entry: dict[str, Any] = {
                        "entity": dict(node),
                        "relationship": dict(rel) if rel else None,
                        "related_entity": dict(other) if other else None,
                    }
                    results.append(entry)

            return results

    def get_entity_subgraph(self, entity_name: str, depth: int = 2) -> list[dict]:
        """
        Traverse the graph from an entity up to `depth` hops.
        Returns all paths with provenance.
        """
        with self.driver.session(database=self.database) as session:
            # depth must be inlined — Cypher does not support parameter substitution in range patterns
            records = session.run(
                f"""
                MATCH path = (start:Entity {{name: $name}})-[*1..{depth}]-(end:Entity)
                RETURN path LIMIT 50
                """,
                name=entity_name,
            )
            paths = []
            for record in records:
                path = record["path"]
                nodes = [dict(n) for n in path.nodes]
                rels = [dict(r) for r in path.relationships]
                paths.append({"nodes": nodes, "relationships": rels})
            return paths

    def get_stats(self) -> dict:
        """Return node and relationship counts."""
        with self.driver.session(database=self.database) as session:
            nodes = session.run("MATCH (e:Entity) RETURN count(e) AS count").single()["count"]
            rels = session.run("MATCH ()-[r:RELATES_TO]->() RETURN count(r) AS count").single()["count"]
            return {"entities": nodes, "relationships": rels}

    def clear(self) -> None:
        """Delete all nodes and relationships (use with caution)."""
        with self.driver.session(database=self.database) as session:
            session.run("MATCH (n) DETACH DELETE n")

    def close(self) -> None:
        self.driver.close()
