"""
graph_retriever.py — Query Neo4j knowledge graph to retrieve relevant
entities, relationships and their provenance for a given user query.
Uses keyword matching + subgraph traversal to build rich context.
"""

import os
import re
from dataclasses import dataclass, field
from openai import AzureOpenAI
from dotenv import load_dotenv
from .graph_store import GraphStore
from src.storage.vector_store import VectorStore

load_dotenv()

client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)

DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

# Common words to skip when building search keywords
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "need", "dare", "ought",
    "in", "on", "at", "to", "for", "of", "with", "by", "from", "up",
    "about", "into", "through", "during", "what", "which", "who", "whom",
    "this", "that", "these", "those", "how", "when", "where", "why",
    "and", "or", "but", "if", "then", "because", "as", "until", "while",
    "i", "me", "my", "we", "our", "you", "your", "he", "she", "they",
}


@dataclass
class GraphSource:
    """A single retrieved subgraph result with provenance."""
    entity_name: str
    entity_type: str
    doc_name: str
    page_number: int
    section: str
    text_span: str
    relationships: list[dict] = field(default_factory=list)
    related_entities: list[dict] = field(default_factory=list)


@dataclass
class GraphRetrievalResult:
    """Full result from graph retrieval."""
    query: str
    keywords: list[str]
    sources: list[GraphSource]
    context_text: str  # formatted context ready for LLM


def _extract_keywords(query: str) -> list[str]:
    """
    Extract meaningful keywords from the query by removing stopwords.
    Returns a list of keywords sorted by length (longer = more specific).
    """
    tokens = re.findall(r"\b[a-zA-Z]{3,}\b", query.lower())
    keywords = [t for t in tokens if t not in STOPWORDS]
    # Deduplicate while preserving order
    seen: set[str] = set()
    unique = []
    for k in keywords:
        if k not in seen:
            seen.add(k)
            unique.append(k)
    # Sort by length descending — longer keywords are more specific
    return sorted(unique, key=len, reverse=True)


def _build_context(sources: list[GraphSource]) -> str:
    """
    Format retrieved graph sources into numbered context text for the LLM.
    Each source includes entity, relationships, and provenance.
    """
    if not sources:
        return "No relevant information found in the knowledge graph."

    blocks: list[str] = []
    for i, src in enumerate(sources, 1):
        lines: list[str] = []
        lines.append(f"[Source {i}]")
        lines.append(f"Document: {src.doc_name}")
        lines.append(f"Page: {src.page_number} | Section: {src.section}")
        lines.append(f"Entity: {src.entity_name} ({src.entity_type})")
        if src.text_span:
            lines.append(f"Text: {src.text_span}")

        if src.relationships:
            rel_notes = []
            for rel in src.relationships[:3]:
                relation = rel.get("relation", "related to")
                other = rel.get("other_entity", "")
                if other:
                    rel_notes.append(f"{src.entity_name} {relation} {other}")
            if rel_notes:
                lines.append(f"Related: {'; '.join(rel_notes)}")

        blocks.append("\n".join(lines))

    return "\n\n---\n\n".join(blocks)


class GraphRetriever:
    """Retrieves relevant subgraph from Neo4j for a given user query."""

    def __init__(self, top_k: int = 5) -> None:
        self.store = GraphStore()
        self.vector_store = VectorStore()
        self.top_k = top_k
        # Cache Qdrant chunks per (page, doc_name) so we don't re-fetch within one query.
        # Key MUST include doc_name — at multi-doc scale, page 5 of Doc 1 != page 5 of Doc 2.
        self._page_chunk_cache: dict[tuple[int, str], list[dict]] = {}

    def retrieve(self, query: str) -> GraphRetrievalResult:
        """
        Main retrieval method:
        1. Extract keywords from query
        2. Search Neo4j for matching entities
        3. For each match, fetch connected relationships
        4. Deduplicate and rank by relevance
        5. Return formatted context with provenance
        """
        keywords = _extract_keywords(query)

        if not keywords:
            return GraphRetrievalResult(
                query=query,
                keywords=[],
                sources=[],
                context_text="No keywords extracted from query.",
            )

        # Search Neo4j for entities matching keywords
        raw_results = self.store.search_by_keywords(keywords, top_k=self.top_k * 2)

        # Deduplicate by entity name
        seen_entities: set[str] = set()
        sources: list[GraphSource] = []

        for result in raw_results:
            entity = result.get("entity", {})
            name = entity.get("name", "")

            if not name or name in seen_entities:
                continue
            seen_entities.add(name)

            # Fetch full relationship subgraph for this entity
            subgraph = self.store.get_entity_subgraph(name, depth=1)

            relationships: list[dict] = []
            related_entities: list[dict] = []

            for path in subgraph:
                path_nodes = path.get("nodes", [])
                path_rels = path.get("relationships", [])

                for rel in path_rels:
                    # Find the other entity in this relationship
                    other_nodes = [n for n in path_nodes if n.get("name") != name]
                    other_name = other_nodes[0].get("name", "") if other_nodes else ""

                    relationships.append({
                        "relation": rel.get("relation", "related to"),
                        "other_entity": other_name,
                        "page_number": rel.get("page_number", entity.get("page_number", 0)),
                        "text_span": rel.get("text_span", ""),
                    })
                    if other_nodes:
                        related_entities.append(other_nodes[0])

            source = GraphSource(
                entity_name=name,
                entity_type=entity.get("type", "Unknown"),
                doc_name=entity.get("doc_name", ""),
                page_number=entity.get("page_number", 0),
                section=entity.get("section", ""),
                text_span=entity.get("text_span", ""),
                relationships=relationships,
                related_entities=related_entities,
            )
            sources.append(source)

            if len(sources) >= self.top_k:
                break

        # Enrich sources with full chunk text from Qdrant
        self._enrich_with_chunks(sources)

        context_text = _build_context(sources)

        return GraphRetrievalResult(
            query=query,
            keywords=keywords,
            sources=sources,
            context_text=context_text,
        )

    def _enrich_with_chunks(self, sources: list[GraphSource]) -> None:
        """
        For each graph source, fetch the actual paragraph chunks from Qdrant
        for that page and replace the short entity text_span with the full text.
        Mutates sources in-place.
        """
        self._page_chunk_cache.clear()

        for source in sources:
            page = source.page_number
            cache_key = (page, source.doc_name)
            if cache_key not in self._page_chunk_cache:
                try:
                    chunks = self.vector_store.get_chunks_by_page(page, limit=8, doc_name=source.doc_name)
                    self._page_chunk_cache[cache_key] = chunks
                except Exception:
                    self._page_chunk_cache[cache_key] = []

            chunks = self._page_chunk_cache[cache_key]
            if not chunks:
                continue

            # Prefer chunks whose section matches; fall back to all chunks on the page
            matching = [c for c in chunks if source.section and source.section.lower() in (c.get("section") or "").lower()]
            candidates = matching if matching else chunks

            # Concatenate all candidate chunks so the LLM sees the full page content
            full_text = "\n\n".join(c.get("text", "").strip() for c in candidates if c.get("text", "").strip())
            if full_text:
                source.text_span = full_text

    def close(self) -> None:
        self.store.close()
