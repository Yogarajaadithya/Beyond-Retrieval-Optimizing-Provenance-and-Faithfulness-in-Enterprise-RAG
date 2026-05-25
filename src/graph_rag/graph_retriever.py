"""
graph_retriever.py — Query the Neo4j lexical-graph knowledge graph (post-2026-05-14
rework) to retrieve relevant chunks-of-mention for a given user query.

Post-rework retrieval flow:
    1. Extract keywords from query
    2. Search Neo4j: entity name OR mentioned-chunk text OR mention text_span
    3. For each matched entity, flatten its mentions[] → candidate sources
    4. Dedupe candidates by chunk_id
    5. Apply per-doc diversification (60% per-doc soft cap, same pattern as Normal RAG)
    6. Cap at top_k overall

Chunk text comes directly from Neo4j :Chunk nodes — no Qdrant call needed.
"""

import os
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from dotenv import load_dotenv
from .graph_store import GraphStore

load_dotenv()

# Pillar 9 (added 2026-05-25): observability toggle. When set to "1", the
# retriever populates GraphRetrievalResult.trace with per-pillar intermediates
# (BM25 top, PPR seeds, PPR top, RRF top, timings). Default off so production
# retrieval pays zero overhead.
TRACE_ENABLED = os.getenv("GRAPH_RAG_TRACE") == "1"


def _now_ms() -> float:
    """Monotonic milliseconds for trace timing checkpoints."""
    return time.perf_counter() * 1000.0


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
    """
    A single retrieved chunk-of-mention with the entity that triggered its retrieval.

    Field semantics in the lexical-graph schema:
      - entity_name / entity_type: the entity whose MENTIONED_IN edge surfaced this chunk
      - doc_name / page_number / section: come from the :Chunk and :Document nodes
      - text_span: the full chunk text (was: short entity span before rework)
      - relationships / related_entities: the entity's 1-hop RELATES_TO edges
      - score: BM25 score from Lucene full-text index (added 2026-05-25 with
        Pillar 1; used by Pillar 2's score-mass diversification)
    """
    entity_name: str
    entity_type: str
    doc_name: str
    page_number: int
    section: str
    text_span: str
    chunk_id: str = ""
    relationships: list[dict] = field(default_factory=list)
    related_entities: list[dict] = field(default_factory=list)
    score: float = 0.0


@dataclass
class GraphRetrievalResult:
    """Full result from graph retrieval."""
    query: str
    keywords: list[str]
    sources: list[GraphSource]
    context_text: str  # formatted context ready for LLM
    # Pillar 9 (added 2026-05-25): per-pillar intermediates captured for
    # observability and the thesis's "what the model did, the steps"
    # logging requirement (professor's specific ask). Populated only when
    # the env var GRAPH_RAG_TRACE=1 is set; otherwise stays empty so normal
    # production retrieval pays nothing for the trace.
    # Keys (when populated):
    #   chunk_direct_tags  : list[str]   — Pillar 5.3 tags that triggered
    #   chunk_direct_top   : list[dict]  — top chunk-direct BM25 hits
    #   bm25_top           : list[dict]  — top entity-mediated BM25 hits
    #   ppr_seeds          : list[str]   — Pillar 4 seeds (top-5 BM25 names)
    #   ppr_top            : list[dict]  — top PPR results (entity, ppr_score)
    #   rrf_top            : list[dict]  — top RRF-fused entities
    #   timings_ms         : dict[str, float] — per-phase milliseconds
    trace: dict = field(default_factory=dict)


def _extract_keywords(query: str) -> list[str]:
    """
    Extract meaningful keywords from the query by removing stopwords.

    Returns a list of keyword tokens that get joined into a Lucene BM25 query
    by graph_store.search_by_keywords. Order is: acronyms first (rare/high-IDF
    terms get search priority), then content words, sorted by length within
    each group.

    Acronym detection (Pillar 1.5, added 2026-05-25):
    Capitalized 2-6 char tokens in the ORIGINAL-CASE query are treated as
    acronyms (ICOI, VPRI, ORSP, SPG, FH). Trailing plural-s is stripped so
    "ICOIs" → ICOI matches the singular entity (Lucene's StandardAnalyzer
    indexes "ICOI Committee" as tokens ["icoi", "committee"] without the
    trailing s, so the query token "icois" would miss otherwise).
    """
    # Step 1: acronyms first (case-sensitive on original text, plural-s stripped)
    acronyms: list[str] = []
    for m in re.finditer(r"\b([A-Z]{2,6})(s?)\b", query):
        acronyms.append(m.group(1).lower())  # desuffixed, lowercased

    # Step 2: regular content tokens (lowercased, stopword-stripped)
    tokens = re.findall(r"\b[a-zA-Z]{3,}\b", query.lower())
    content = [t for t in tokens if t not in STOPWORDS]

    # Merge with acronyms first, dedupe preserving order
    merged = list(acronyms) + content
    seen: set[str] = set()
    unique = []
    for k in merged:
        if k and k not in seen:
            seen.add(k)
            unique.append(k)

    # Keep acronyms at their leading positions; sort the content portion by
    # length descending (longer content words = more specific) — this matters
    # less now with Lucene BM25 but preserved for parity with the pre-Pillar-1
    # behaviour the older _diversify functions assumed.
    n_acr = len(acronyms)
    head = unique[:n_acr]
    tail = sorted(unique[n_acr:], key=len, reverse=True)
    return head + tail


def _rrf_fuse(
    bm25_results: list[dict],
    ppr_results: list[dict],
    k: int = 60,
) -> list[dict]:
    """
    Reciprocal Rank Fusion of BM25 + PPR entity lists.

    Pillar 4 (added 2026-05-25 per Round-3 architecture spec):
    BM25 ranks entities by keyword-textual relevance to the query; PPR
    seeded on BM25-top-K promotes graph-connected entities that pure
    keyword scoring misses. RRF blends the two ranks into a single
    ordering with the canonical `1 / (k + rank)` formula.

    For each entity by name, sum the RRF contribution from each list it
    appears in. Entities found by both retrievers get the highest fused
    scores. The fused list preserves the FIRST occurrence's record
    (mentions, relationships, bm25_score, ppr_score), augmenting with
    the other retriever's score when both find the same entity.

    Args:
        bm25_results: from `GraphStore.search_by_keywords` (rank-ordered)
        ppr_results:  from `GraphStore.search_by_ppr`     (rank-ordered)
        k:            RRF constant; 60 is the canonical default

    Returns:
        List of dicts with the same shape as `search_by_keywords`, plus
        `rrf_score` (the fused score, used for downstream ordering) and
        `bm25_score` / `ppr_score` (the individual retriever scores).
        Ordered by `rrf_score` descending.
    """
    scores: dict[str, float] = {}
    records: dict[str, dict] = {}

    for rank, r in enumerate(bm25_results, start=1):
        name = (r.get("entity") or {}).get("name", "")
        if not name:
            continue
        scores[name] = scores.get(name, 0.0) + 1.0 / (k + rank)
        if name not in records:
            records[name] = {**r, "ppr_score": 0.0}

    for rank, r in enumerate(ppr_results, start=1):
        name = (r.get("entity") or {}).get("name", "")
        if not name:
            continue
        scores[name] = scores.get(name, 0.0) + 1.0 / (k + rank)
        if name not in records:
            # PPR-only entity — propagate full record but ensure bm25_score = 0
            records[name] = {**r, "bm25_score": 0.0}
        else:
            # Already from BM25 — merge in PPR score
            records[name]["ppr_score"] = r.get("ppr_score", 0.0)

    fused: list[dict] = []
    for name, score in scores.items():
        rec = records[name]
        rec["rrf_score"] = score
        fused.append(rec)

    fused.sort(key=lambda r: r["rrf_score"], reverse=True)
    return fused


def _classify_question(query: str) -> list[str]:
    """
    Classify the query into structural classes that map to chunk-text tags
    set by Pillar 5.2 (see _tag_chunks_pillar52.py).

    Returns a list of chunk-property names to OR-filter on, e.g. ["has_deadline"].
    Empty list = no chunk-direct path triggered (entity-mediated only).

    Pillar 5.3 (added 2026-05-25 per Round-3 architecture spec):
    Questions about deadlines and modal obligations tend to be answered by
    chunk prose carrying structural patterns ("within 24 hours", "must")
    rather than by named entities. Entity-mediated retrieval (the existing
    BM25 path) misses these because the answer is not anchored on an entity
    name. Classifying the question lets us trigger a parallel chunk-direct
    retrieval pass restricted to tagged chunks — partially addresses F3.
    """
    ql = query.lower()
    tags: list[str] = []

    deadline_signals = (
        "how many hour", "how many day", "how many week",
        "how long", "how often", "by when", "when must",
        "what timeframe", "how soon", "what time",
    )
    if "within" in ql or any(s in ql for s in deadline_signals):
        tags.append("has_deadline")

    modal_signals = (
        "must", "shall", "required", "obligation",
        "responsible for", "responsibility",
        "prohibited", "may not", "allowed", "permitted",
        "who is responsible", "who must",
    )
    if any(s in ql for s in modal_signals):
        tags.append("has_modal")

    return tags


def _build_context(sources: list[GraphSource]) -> str:
    """Format retrieved sources as numbered [Source N] blocks for the LLM."""
    if not sources:
        return "No relevant information found in the knowledge graph."

    blocks: list[str] = []
    for i, src in enumerate(sources, 1):
        lines: list[str] = [
            f"[Source {i}]",
            f"Document: {src.doc_name}",
            f"Page: {src.page_number} | Section: {src.section}",
            f"Entity: {src.entity_name} ({src.entity_type})",
        ]
        if src.text_span:
            lines.append(f"Text: {src.text_span}")

        if src.relationships:
            rel_notes = []
            for rel in src.relationships[:3]:
                relation = rel.get("relation", "related to")
                other = rel.get("other_entity") or rel.get("other") or ""
                if other:
                    rel_notes.append(f"{src.entity_name} {relation} {other}")
            if rel_notes:
                lines.append(f"Related: {'; '.join(rel_notes)}")

        blocks.append("\n".join(lines))

    return "\n\n---\n\n".join(blocks)


def _diversify_by_doc(
    candidates: list[GraphSource],
    top_k: int,
    max_per_doc_pct: float = 0.6,
) -> list[GraphSource]:
    """
    Apply per-doc soft cap diversification (same pattern as Normal RAG).
    For top_k=5: cap = ceil(0.6 * 5) = 3 per doc.
    Falls back to highest-position skipped candidates if cap leaves us under top_k.

    NOTE (2026-05-25): kept as the fallback / historical baseline. New default
    is _diversify_by_score_mass (Pillar 2) which caps per-doc CUMULATIVE BM25
    score-mass instead of count — handles lopsided-corpus diversity more
    cleanly than a flat count cap.
    """
    if not candidates:
        return []

    cap = max(1, int(top_k * max_per_doc_pct + 0.5))

    selected: list[GraphSource] = []
    skipped: list[GraphSource] = []
    doc_count: dict[str, int] = {}

    for c in candidates:
        doc = c.doc_name or ""
        if doc_count.get(doc, 0) >= cap:
            skipped.append(c)
            continue
        selected.append(c)
        doc_count[doc] = doc_count.get(doc, 0) + 1
        if len(selected) >= top_k:
            return selected

    # Underfilled — fill with highest-ranked skipped
    for c in skipped:
        if len(selected) >= top_k:
            break
        selected.append(c)

    return selected[:top_k]


def _diversify_by_score_mass(
    candidates: list[GraphSource],
    top_k: int,
    max_per_doc_share: float = 0.4,
) -> list[GraphSource]:
    """
    Pillar 2 (added 2026-05-25 from Round-3 Graph-RAG research):
    score-mass per-doc cap.

    Replaces the count-based 60% cap with a BM25-score-mass cap: no single
    document may contribute more than `max_per_doc_share` (default 40%) of
    the *selected candidates' cumulative BM25 score sum*. This handles the
    one-dominant-doc condition more principled than count-capping, because
    a doc's "load" on the result set is measured in *information mass*
    (how much it dominates the score distribution), not just slot count.

    Saving condition (per Round-3 research spec): **always allow the
    top-scored candidate from each doc**, regardless of mass. Without this
    saving condition the first candidate from the dominant doc would be
    blocked (its share starts at 100%). With it, every doc gets at least
    one representative; the cap only fires on the second+ candidate from
    a doc once enough non-dominant candidates have been selected.

    Assumes `candidates` is already sorted by score descending (which it
    is — the upstream `search_by_keywords` BM25 query returns in that order
    and the flattening loop preserves it).
    """
    if not candidates:
        return []

    selected: list[GraphSource] = []
    skipped: list[GraphSource] = []
    doc_score: dict[str, float] = {}
    doc_seen: set[str] = set()

    for c in candidates:
        if len(selected) >= top_k:
            break
        doc = c.doc_name or ""

        # Saving condition: top-scored candidate from each doc always passes
        # (per the research spec's `OR rank(h.s) <= 1` clause). This ensures
        # smaller docs get at least one representative even if the dominant
        # doc's mass is huge.
        if doc not in doc_seen:
            doc_seen.add(doc)
            selected.append(c)
            doc_score[doc] = doc_score.get(doc, 0.0) + c.score
            continue

        # Subsequent candidates from a doc face the score-mass cap.
        proposed_doc_score = doc_score.get(doc, 0.0) + c.score
        proposed_total = sum(s.score for s in selected) + c.score
        if proposed_total > 0 and proposed_doc_score / proposed_total > max_per_doc_share:
            skipped.append(c)
            continue

        selected.append(c)
        doc_score[doc] = proposed_doc_score

    # Underfilled — fall back to score order on the skipped pool
    for c in skipped:
        if len(selected) >= top_k:
            break
        selected.append(c)

    return selected[:top_k]


class GraphRetriever:
    """Retrieves relevant chunks-of-mention from the Neo4j lexical graph."""

    def __init__(self, top_k: int = 5) -> None:
        self.store = GraphStore()
        self.top_k = top_k

    def retrieve(self, query: str) -> GraphRetrievalResult:
        """
        Retrieve chunks via entity keyword match + their :MENTIONED_IN edges.

        Steps:
          1. Extract keywords
          2. Search by keyword → entity records with mentions[] + relationships[]
          3. Flatten to (entity, mention) candidates
          4. Dedupe by chunk_id
          5. Apply per-doc diversification
          6. Build GraphSource list (cap at top_k)
        """
        # Pillar 9 trace scaffolding (populated only when TRACE_ENABLED).
        trace: dict = {} if TRACE_ENABLED else {}
        t_start = _now_ms() if TRACE_ENABLED else 0.0

        keywords = _extract_keywords(query)

        if not keywords:
            return GraphRetrievalResult(
                query=query,
                keywords=[],
                sources=[],
                context_text="No keywords extracted from query.",
                trace={"reason": "no_keywords_extracted"} if TRACE_ENABLED else {},
            )

        if TRACE_ENABLED:
            trace["keywords"] = keywords

        candidates: list[GraphSource] = []
        seen_chunks: set[str] = set()

        # === Pillar 5.3 — chunk-direct path (FIRST, highest priority) =========
        # If the question class matches a chunk-text tag (has_deadline /
        # has_modal), pull tagged chunks directly via BM25 on chunk text
        # BEFORE the entity-mediated path. Chunks landing here claim early
        # seen_chunks slots and survive into top-K after diversification.
        # Empty list = no chunk-direct path triggered.
        t_cd_start = _now_ms() if TRACE_ENABLED else 0.0
        tags = _classify_question(query)
        chunk_hits: list[dict] = []
        if tags:
            chunk_hits = self.store.search_chunks_by_keywords(
                keywords,
                top_k=self.top_k * 2,
                require_any_tag=tags,
            )
            tag_label = "+".join(t.replace("has_", "") for t in tags)
            for hit in chunk_hits:
                cid = hit.get("chunk_id", "") or ""
                if not cid or cid in seen_chunks:
                    continue
                seen_chunks.add(cid)
                candidates.append(GraphSource(
                    entity_name=f"[chunk-direct: {tag_label}]",
                    entity_type="ChunkDirect",
                    doc_name=hit.get("doc_name", "") or "",
                    page_number=hit.get("page_number", 0) or 0,
                    section=hit.get("section", "") or "",
                    text_span=hit.get("text", "") or "",
                    chunk_id=cid,
                    relationships=[],
                    related_entities=[],
                    score=float(hit.get("bm25_score", 0.0) or 0.0),
                ))
        if TRACE_ENABLED:
            trace["chunk_direct_tags"] = tags
            trace["chunk_direct_top"] = [
                {
                    "doc_name":    h.get("doc_name", ""),
                    "page_number": h.get("page_number", 0),
                    "section":     h.get("section", ""),
                    "bm25_score":  round(float(h.get("bm25_score") or 0.0), 4),
                    "has_deadline": bool(h.get("has_deadline")),
                    "has_modal":    bool(h.get("has_modal")),
                }
                for h in chunk_hits[:10]
            ]
            trace["timings_ms"] = {"chunk_direct": round(_now_ms() - t_cd_start, 1)}

        # === Entity-mediated path (BM25 + Pillar 4 PPR fused via RRF) ==========
        # Cast a wide net — search_by_keywords returns one entity record per match,
        # already aggregating its mentions + relationships
        t_bm25_start = _now_ms() if TRACE_ENABLED else 0.0
        bm25_results = self.store.search_by_keywords(keywords, top_k=self.top_k * 4)
        if TRACE_ENABLED:
            trace["bm25_top"] = [
                {
                    "name":  r["entity"]["name"],
                    "type":  r["entity"]["type"],
                    "score": round(float(r.get("bm25_score") or 0.0), 4),
                }
                for r in bm25_results[:10]
            ]
            trace["timings_ms"]["bm25"] = round(_now_ms() - t_bm25_start, 1)

        # Pillar 4 (added 2026-05-25): Personalized PageRank seeded on top-N
        # BM25 entities promotes graph-connected entities that pure keyword
        # scoring misses (e.g., "VPRI" seeded on a query about appeals
        # surfaces "ICOI Committee" via RELATES_TO even if "appeal" is not
        # in its name). BM25 + PPR ranks are fused via Reciprocal Rank Fusion
        # (k=60) into a single ordering. Number of seeds (5) balances signal
        # strength vs over-personalization; smaller corpus → fewer seeds.
        t_ppr_start = _now_ms() if TRACE_ENABLED else 0.0
        ppr_seed_count = 5
        ppr_seeds = [r["entity"]["name"] for r in bm25_results[:ppr_seed_count]]
        if ppr_seeds:
            ppr_results = self.store.search_by_ppr(
                ppr_seeds, top_k=self.top_k * 4
            )
        else:
            ppr_results = []
        raw_results = _rrf_fuse(bm25_results, ppr_results, k=60)
        if TRACE_ENABLED:
            trace["ppr_seeds"] = ppr_seeds
            trace["ppr_top"] = [
                {
                    "name":  r["entity"]["name"],
                    "score": round(float(r.get("ppr_score") or 0.0), 4),
                }
                for r in ppr_results[:10]
            ]
            trace["rrf_top"] = [
                {
                    "name":       r["entity"]["name"],
                    "rrf_score":  round(float(r.get("rrf_score") or 0.0), 5),
                    "bm25_score": round(float(r.get("bm25_score") or 0.0), 4),
                    "ppr_score":  round(float(r.get("ppr_score") or 0.0), 4),
                }
                for r in raw_results[:10]
            ]
            trace["timings_ms"]["ppr_plus_rrf"] = round(_now_ms() - t_ppr_start, 1)

        # Flatten each entity into candidate sources (one per chunk it's mentioned in)

        for result in raw_results:
            entity = result.get("entity", {})
            ent_name = entity.get("name", "")
            ent_type = entity.get("type", "Unknown")
            if not ent_name:
                continue

            mentions = result.get("mentions", [])
            relationships = result.get("relationships", [])
            # Pillar 4 (2026-05-25): score is now the RRF-fused BM25+PPR rank
            # signal, not raw BM25. Falls back to bm25_score if RRF wasn't
            # populated (e.g., the BM25-only legacy path). Propagated into
            # every candidate from this entity for downstream diversification.
            entity_score = float(
                result.get("rrf_score")
                or result.get("bm25_score", 0.0)
                or 0.0
            )

            # Normalize relationship format for downstream consumers (frontend expects 'other_entity')
            normalized_rels = [
                {
                    "relation":    r.get("relation", "related to"),
                    "other_entity": r.get("other", ""),
                    "page_number": r.get("page_number", 0),
                    "text_span":   r.get("text_span", ""),
                    "doc_name":    r.get("doc_name", ""),
                }
                for r in relationships
            ]
            related_entities = [{"name": r.get("other", "")} for r in relationships if r.get("other")]

            if not mentions:
                # Entity with no MENTIONED_IN edges (rare — e.g., missing chunks at ingest time)
                # Emit a source with empty chunk text so the entity still contributes context
                candidates.append(GraphSource(
                    entity_name=ent_name,
                    entity_type=ent_type,
                    doc_name="",
                    page_number=0,
                    section="",
                    text_span="",
                    chunk_id="",
                    relationships=normalized_rels,
                    related_entities=related_entities,
                    score=entity_score,
                ))
                continue

            for mention in mentions:
                chunk_id = mention.get("chunk_id", "")
                if chunk_id and chunk_id in seen_chunks:
                    continue  # don't emit the same chunk twice
                if chunk_id:
                    seen_chunks.add(chunk_id)
                candidates.append(GraphSource(
                    entity_name=ent_name,
                    entity_type=ent_type,
                    doc_name=mention.get("doc_name", "") or "",
                    page_number=mention.get("page_number", 0) or 0,
                    section=mention.get("section", "") or "",
                    text_span=mention.get("text", "") or "",  # full chunk text now
                    chunk_id=chunk_id,
                    relationships=normalized_rels,
                    related_entities=related_entities,
                    score=entity_score,
                ))

        # Apply per-doc diversification to avoid one doc dominating
        # Pillar 2 (2026-05-25): score-mass per-doc cap was implemented and
        # tested as _diversify_by_score_mass with a 40% threshold from the
        # Round-3 research spec. Empirically, the cap was **too aggressive at
        # 12-doc scale**: after the dominant doc's top-1 entity passed (via
        # the saving condition), all subsequent dominant-doc candidates got
        # capped, pulling in lower-relevance entities from other docs just to
        # fill the top-K. Q-5.1 regressed back to "ICOI oversight body not
        # identified in sources" because the deep Doc 6 §7 content was forced
        # out. Matches the research's own caveat: "Pillar 2 only needed if
        # Pillar 1 alone doesn't get FH below 40% mass threshold; likely
        # overkill at 12-doc scale once IDF is doing the heavy lifting."
        # Decision (2026-05-25): keep _diversify_by_score_mass available for
        # future re-enable at 100+ doc scale; revert to count-based cap for
        # the current corpus. The 12-doc-too-aggressive observation is a
        # thesis-valuable scale-specific finding (see Pillar 2 logging in
        # mdfiles/03-findings/2026-05-25_pillar-1-bm25-implemented-verified.md).
        t_div_start = _now_ms() if TRACE_ENABLED else 0.0
        sources = _diversify_by_doc(candidates, self.top_k)
        if TRACE_ENABLED:
            trace["candidates_pre_diversify"] = len(candidates)
            trace["timings_ms"]["diversify"] = round(_now_ms() - t_div_start, 1)
            trace["final_sources"] = [
                {
                    "entity":      s.entity_name,
                    "type":        s.entity_type,
                    "doc_name":    s.doc_name,
                    "page_number": s.page_number,
                    "section":     s.section,
                    "chunk_id":    s.chunk_id,
                    "score":       round(s.score, 5),
                }
                for s in sources
            ]
            trace["timings_ms"]["total"] = round(_now_ms() - t_start, 1)

        context_text = _build_context(sources)

        return GraphRetrievalResult(
            query=query,
            keywords=keywords,
            sources=sources,
            context_text=context_text,
            trace=trace,
        )

    def close(self) -> None:
        self.store.close()
