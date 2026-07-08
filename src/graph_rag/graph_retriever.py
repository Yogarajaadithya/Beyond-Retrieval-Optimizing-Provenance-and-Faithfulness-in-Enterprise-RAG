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
from dataclasses import dataclass, field
from dotenv import load_dotenv
from .graph_store import GraphStore

load_dotenv()

# Pillar 9 (added 2026-05-25): observability toggle. When set to "1", the
# retriever populates GraphRetrievalResult.trace with per-pillar intermediates
# (BM25 top, PPR seeds, PPR top, RRF top, timings). Default off so production
# retrieval pays zero overhead.
TRACE_ENABLED = os.getenv("GRAPH_RAG_TRACE") == "1"

# Phase A retune (2026-06-02): direct-channel floor. A chunk that the
# chunk-direct Lucene BM25 channel ranks #1 with a confidently-high score is a
# strong lexical exact-match for the query's distinctive terms — yet on
# relational/balanced queries the two *correlated* graph channels (entity + PPR)
# could out-vote it in chunk-RRF and per-doc diversification could crowd out its
# doc, dropping the answer chunk from the top-K (root cause of the TQ-036/073/
# 074/078 regressions found by the flip-verification workflow). The floor
# guarantees the #1 direct hit a final slot whenever its BM25 score clears this
# threshold, so a clear exact-match prose chunk can never be displaced by
# correlated graph consensus. Threshold chosen well below observed answer-chunk
# scores (15+) and above typical distractor noise (~4-6) so it fires on
# confident matches only, not on weak topically-adjacent chunks (which would
# otherwise erode abstention on unanswerable queries).
DIRECT_FLOOR_MIN_SCORE = 6.0

# Metadata-boost (opt-in, default OFF; enabled only for the Nestlé corpus via the
# API). Fixes short keyword-dense header/metadata facts ("Issuing department X",
# "Approved by Y") that plain BM25 catches but that get out-voted in RRF and fall
# below the score-based DIRECT_FLOOR. When on, the floor becomes RANK-based:
# guarantee the top *non-noise* chunk-direct hit a slot regardless of absolute
# score (>= METADATA_FLOOR_MIN_SCORE), after skipping LlamaParse image/layout
# caption chunks ("Photograph of…", "Full page background image…") that pollute
# the fulltext index on image-heavy corporate PDFs. Corpus 1 never sets this flag,
# so its retrieval path is byte-for-byte unchanged.
METADATA_FLOOR_MIN_SCORE = 2.0
_NOISE_CHUNK_PREFIXES = (
    "photograph of", "full page background image", "red horizontal striped graphic",
    "background image", "image showing", "photo of", "illustration of",
    "graphic showing", "cover image", "decorative", "icon ",
)


def _is_noise_chunk(text: str) -> bool:
    """True for LlamaParse image-caption / layout chunks that carry no QA content."""
    t = (text or "").strip().lower()
    if not t:
        return True
    if t.startswith(_NOISE_CHUNK_PREFIXES):
        return True
    # very short chunks that are pure layout markers
    if len(t) < 60 and ("thumbnail" in t or "document thumbnail" in t):
        return True
    return False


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


def _route_query(query: str) -> tuple[str, dict[str, float]]:
    """
    Lightweight Adaptive-RAG-style query router (Phase A, 2026-06-02).

    Classifies the query into a coarse type and returns per-channel RRF
    weights for the multi-channel fusion in `GraphRetriever.retrieve`.
    Purely lexical + zero-LLM, so it adds no latency or cost and stays
    fully vectorless.

    Channels weighted:
        'entity'    — entity-mediated BM25 + PPR + RRF (relational strength)
        'direct'    — BM25 directly on chunk text (prose-fact recall)
        'chunk_ppr' — chunk-in-PPR structural recall (HippoRAG-2 Tier 1)

    Rationale (per mdfiles/05-research/2026-06-01_graphrag-attribute-fact-fixes):
        Relational questions ("which committee recommends…") are answered best
        by the entity graph + PPR. Factual/attribute questions ("how many
        members…", "report within how many hours") are answered by prose
        chunks that frequently match no entity — so they lean on the two
        chunk channels. The 'direct' channel is ALWAYS active (weight ≥ 0.6),
        which is the single biggest recall fix vs the old entity-only path.

    Returns:
        (qtype, weights) where weights maps channel name → RRF multiplier.
    """
    ql = query.lower()

    relational_signals = (
        "who approve", "who approves", "who is responsible", "who must",
        "which committee", "which body", "which office", "which board",
        "who can", "report to", "reports to", "relationship between",
        "oversee", "responsible for", "appeal to", "who reviews",
        "who decides", "who appoints", "reports directly",
    )
    factual_signals = (
        "how many", "how much", "what is the", "what are the", "how long",
        "how often", "what percentage", "list the", "name the", "within",
        "what time", "deadline", "what fraction", "how frequently",
    )

    is_relational = any(s in ql for s in relational_signals)
    is_factual = any(s in ql for s in factual_signals)

    # Weights are tuned so the *independent* precision channel (direct BM25 on
    # chunk text) is not out-voted by the two *correlated* graph channels
    # (entity + chunk_ppr both walk the entity/mention graph). For factual
    # questions the answer is a specific sentence → direct must dominate so the
    # exact-match chunk wins a top slot before per-doc diversification. For
    # relational questions the answer lives in graph structure → entity +
    # chunk_ppr dominate. (See _phaseA smoke / 2026-06-02 Phase A finding.)
    if is_relational and not is_factual:
        return "relational", {"entity": 1.0, "direct": 0.5, "chunk_ppr": 1.0}
    if is_factual and not is_relational:
        return "factual", {"entity": 0.6, "direct": 2.0, "chunk_ppr": 0.6}
    # mixed signals or neither — balanced; every channel active
    return "balanced", {"entity": 1.0, "direct": 1.0, "chunk_ppr": 0.7}


def _rrf_fuse_chunks(
    channel_rankings: list[tuple[str, list[str], float]],
    k: int = 60,
) -> list[tuple[str, float, dict[str, int]]]:
    """
    Reciprocal Rank Fusion over multiple ranked chunk-id lists (Phase A).

    Unlike `_rrf_fuse` (which fuses entity records by entity name), this fuses
    at the CHUNK level so the three retrieval channels — entity-mediated,
    chunk-direct BM25, and chunk-in-PPR — vote on the same unit (a chunk_id).
    A chunk surfaced by several channels accumulates RRF mass and ranks high.

    Args:
        channel_rankings: list of (channel_name, ordered_chunk_ids, weight).
                          Each list is assumed already rank-ordered (best first).
                          `weight` scales that channel's RRF contribution
                          (set by `_route_query` per query type).
        k:                RRF constant; 60 is canonical.

    Returns:
        list of (chunk_id, fused_score, per_channel_rank) sorted by
        fused_score descending. per_channel_rank maps channel→rank for trace.
    """
    scores: dict[str, float] = {}
    ranks: dict[str, dict[str, int]] = {}
    for name, chunk_ids, weight in channel_rankings:
        for rank, cid in enumerate(chunk_ids, start=1):
            if not cid:
                continue
            scores[cid] = scores.get(cid, 0.0) + weight * (1.0 / (k + rank))
            ranks.setdefault(cid, {})[name] = rank
    fused = [(cid, sc, ranks[cid]) for cid, sc in scores.items()]
    fused.sort(key=lambda x: x[1], reverse=True)
    return fused


def _chunk_source_from_hit(
    hit: dict,
    entity_label: str,
    entity_type: str,
) -> "GraphSource":
    """
    Build a GraphSource from a raw chunk hit (chunk-direct or chunk-PPR
    channel) where no specific entity mediated the retrieval. Provenance
    (doc/page/section/text) comes straight off the :Chunk node; the
    entity slot carries a channel label for trace/UI legibility.
    """
    return GraphSource(
        entity_name=entity_label,
        entity_type=entity_type,
        doc_name=hit.get("doc_name", "") or "",
        page_number=hit.get("page_number", 0) or 0,
        section=hit.get("section", "") or "",
        text_span=hit.get("text", "") or "",
        chunk_id=hit.get("chunk_id", "") or "",
        relationships=[],
        related_entities=[],
        score=float(hit.get("bm25_score") or hit.get("ppr_score") or 0.0),
    )


def _dedupe_preserve(seq: list[str]) -> list[str]:
    """Dedupe a list of ids preserving first-seen order (drops falsy)."""
    seen: set[str] = set()
    out: list[str] = []
    for x in seq:
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _build_context(
    sources: list[GraphSource],
    include_related: bool = False,
) -> str:
    """
    Format retrieved sources as numbered [Source N] blocks for the LLM.

    Args:
        sources:         retrieved GraphSource list (post-diversification)
        include_related: if True, append a `Related: ...` line per source
                         listing the entity's :RELATES_TO graph neighbours.
                         **Default False as of 2026-05-26** — see below.

    Why include_related defaults to False (2026-05-26):
        The [[2026-05-26_graph_overclaim_mitigation_experiment]] showed
        that the Related: line caused the LLM to conflate graph-adjacency
        with chunk-text-stated content — producing the canonical Q-3.2
        "ICOI Committee recommends to the President" over-claim where the
        cited chunks said no such thing. Treatment B (drop the Related:
        line) dropped relational RED claims from 6/25 to 0/21 and Q-3.2
        RED claims from 6 to 0, with no loss of answer rate.

        Set include_related=True only for:
          - ablation experiments comparing with-Related vs without-Related
          - diagnostic / research paths where the LLM is told explicitly
            not to cite the Related lines
    """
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

        if include_related and src.relationships:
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
    """Retrieves relevant chunks-of-mention from the Neo4j lexical graph.

    Phase A (2026-06-02) made retrieval multi-channel. The constructor flags
    let the ablation runner isolate each channel's contribution; all default
    ON (the full Phase A stack):
        use_entity      — entity-mediated BM25 + PPR + RRF (the pre-Phase-A path)
        use_ppr         — Personalized PageRank on entities (Pillar 4)
        use_chunk_direct— always-on BM25 directly on chunk text (recall fix)
        use_chunk_ppr   — chunk-in-PPR structural recall (HippoRAG-2 Tier 1)
    """

    def __init__(
        self,
        top_k: int = 5,
        *,
        use_entity: bool = True,
        use_ppr: bool = True,
        use_chunk_direct: bool = True,
        use_chunk_ppr: bool = True,
        ppr_seed_count: int = 5,
        metadata_boost: bool = False,
    ) -> None:
        self.store = GraphStore()
        self.top_k = top_k
        self.use_entity = use_entity
        self.use_ppr = use_ppr
        self.use_chunk_direct = use_chunk_direct
        self.use_chunk_ppr = use_chunk_ppr
        self.ppr_seed_count = ppr_seed_count
        self.metadata_boost = metadata_boost   # opt-in; enabled only for corpus 2

    def retrieve(self, query: str) -> GraphRetrievalResult:
        """
        Multi-channel vectorless retrieval (Phase A, 2026-06-02).

        Three retrieval channels each produce a ranked list of chunk_ids; a
        chunk-level Reciprocal Rank Fusion (with query-routed channel weights)
        merges them into one ordering. This lifts the entity-mediation ceiling
        that capped Graph RAG at 48/100 — prose attribute-facts/rules that were
        never extracted as entity triples now surface via the two chunk
        channels. Stays fully vectorless (BM25 + Personalized PageRank only).

        Channels:
          1. ENTITY    — BM25 on entity names + Pillar-4 PPR, RRF-fused, then
                         flattened to the chunks those entities are mentioned in.
                         (the pre-Phase-A path; strongest on relational queries)
          2. DIRECT    — BM25 directly on chunk TEXT, always-on (untagged), plus
                         a high-weight tagged boost when the question is a
                         deadline/modal class (generalises Pillar 5.3).
          3. CHUNK_PPR — Personalized PageRank over the hetero Entity+Chunk
                         graph seeded on the BM25 entities, returning the
                         highest-PPR chunks (HippoRAG-2 Tier 1 structural recall).

        Steps:
          1. Extract keywords; route query → (qtype, channel weights)
          2. Run the (enabled) channels → per-channel ranked chunk_id lists
          3. Chunk-level RRF fuse → unified chunk ordering
          4. Rebuild GraphSource per fused chunk (entity attribution preferred)
          5. Per-doc diversification, cap at top_k
        """
        # Pillar 9 trace scaffolding (populated only when TRACE_ENABLED).
        trace: dict = {}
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

        qtype, weights = _route_query(query)
        tags = _classify_question(query)

        if TRACE_ENABLED:
            trace["keywords"] = keywords
            trace["query_type"] = qtype
            trace["channel_weights"] = weights
            trace["chunk_direct_tags"] = tags
            trace["timings_ms"] = {}

        # chunk_id -> GraphSource (entity-mediated entries are richer, so they
        # are written first and win on collision); channels vote on chunk_ids.
        chunk_meta: dict[str, GraphSource] = {}
        channels: list[tuple[str, list[str], float]] = []
        ppr_seeds: list[str] = []

        # === Channel 1 — entity-mediated (BM25 + Pillar-4 PPR + RRF) ===========
        if self.use_entity:
            t_ent = _now_ms() if TRACE_ENABLED else 0.0
            bm25_results = self.store.search_by_keywords(keywords, top_k=self.top_k * 4)
            ppr_seeds = [
                r["entity"]["name"] for r in bm25_results[:self.ppr_seed_count]
            ]
            if self.use_ppr and ppr_seeds:
                ppr_results = self.store.search_by_ppr(ppr_seeds, top_k=self.top_k * 4)
            else:
                ppr_results = []
            fused_entities = _rrf_fuse(bm25_results, ppr_results, k=60)

            entity_chunk_ids: list[str] = []
            for result in fused_entities:
                entity = result.get("entity", {})
                ent_name = entity.get("name", "")
                ent_type = entity.get("type", "Unknown")
                if not ent_name:
                    continue
                mentions = result.get("mentions", [])
                if not mentions:
                    # Chunk-less entity: contributes no chunk text (and, with
                    # include_related=False, no Related line) — skip as noise.
                    continue
                entity_score = float(
                    result.get("rrf_score") or result.get("bm25_score", 0.0) or 0.0
                )
                normalized_rels = [
                    {
                        "relation":     r.get("relation", "related to"),
                        "other_entity": r.get("other", ""),
                        "page_number":  r.get("page_number", 0),
                        "text_span":    r.get("text_span", ""),
                        "doc_name":     r.get("doc_name", ""),
                    }
                    for r in result.get("relationships", [])
                ]
                related_entities = [
                    {"name": r.get("other", "")}
                    for r in result.get("relationships", [])
                    if r.get("other")
                ]
                for mention in mentions:
                    cid = mention.get("chunk_id", "")
                    if not cid:
                        continue
                    entity_chunk_ids.append(cid)
                    if cid not in chunk_meta:
                        chunk_meta[cid] = GraphSource(
                            entity_name=ent_name,
                            entity_type=ent_type,
                            doc_name=mention.get("doc_name", "") or "",
                            page_number=mention.get("page_number", 0) or 0,
                            section=mention.get("section", "") or "",
                            text_span=mention.get("text", "") or "",
                            chunk_id=cid,
                            relationships=normalized_rels,
                            related_entities=related_entities,
                            score=entity_score,
                        )
            entity_chunk_ids = _dedupe_preserve(entity_chunk_ids)
            channels.append(("entity", entity_chunk_ids, weights["entity"]))

            if TRACE_ENABLED:
                trace["bm25_top"] = [
                    {"name": r["entity"]["name"], "type": r["entity"]["type"],
                     "score": round(float(r.get("bm25_score") or 0.0), 4)}
                    for r in bm25_results[:10]
                ]
                trace["ppr_seeds"] = ppr_seeds
                trace["ppr_top"] = [
                    {"name": r["entity"]["name"],
                     "score": round(float(r.get("ppr_score") or 0.0), 4)}
                    for r in ppr_results[:10]
                ]
                trace["rrf_top"] = [
                    {"name": r["entity"]["name"],
                     "rrf_score":  round(float(r.get("rrf_score") or 0.0), 5),
                     "bm25_score": round(float(r.get("bm25_score") or 0.0), 4),
                     "ppr_score":  round(float(r.get("ppr_score") or 0.0), 4)}
                    for r in fused_entities[:10]
                ]
                trace["timings_ms"]["entity"] = round(_now_ms() - t_ent, 1)

        # === Channel 2 — chunk-direct BM25 (always-on, untagged) ===============
        top_direct_hit: dict | None = None
        direct_hits: list[dict] = []   # captured for the metadata-boost rank-based floor
        if self.use_chunk_direct:
            t_cd = _now_ms() if TRACE_ENABLED else 0.0
            direct_hits = self.store.search_chunks_by_keywords(
                keywords, top_k=self.top_k * 4, require_any_tag=None
            )
            top_direct_hit = direct_hits[0] if direct_hits else None
            direct_chunk_ids: list[str] = []
            for hit in direct_hits:
                cid = hit.get("chunk_id", "") or ""
                if not cid:
                    continue
                direct_chunk_ids.append(cid)
                if cid not in chunk_meta:
                    chunk_meta[cid] = _chunk_source_from_hit(
                        hit, "[chunk-direct]", "ChunkDirect"
                    )
            channels.append(("direct", _dedupe_preserve(direct_chunk_ids), weights["direct"]))

            # Tagged boost: deadline/modal questions get a high-weight channel
            # of tag-filtered chunks (preserves the verified Pillar-5.3 Q-1.1
            # 24-hour-rule behaviour inside the new fusion).
            tagged_hits: list[dict] = []
            if tags:
                tagged_hits = self.store.search_chunks_by_keywords(
                    keywords, top_k=self.top_k * 2, require_any_tag=tags
                )
                tag_label = "+".join(t.replace("has_", "") for t in tags)
                tagged_chunk_ids: list[str] = []
                for hit in tagged_hits:
                    cid = hit.get("chunk_id", "") or ""
                    if not cid:
                        continue
                    tagged_chunk_ids.append(cid)
                    if cid not in chunk_meta:
                        chunk_meta[cid] = _chunk_source_from_hit(
                            hit, f"[chunk-direct: {tag_label}]", "ChunkDirect"
                        )
                channels.append(("tagged", _dedupe_preserve(tagged_chunk_ids), 1.2))

            if TRACE_ENABLED:
                trace["direct_chunk_top"] = [
                    {"doc_name": h.get("doc_name", ""), "page_number": h.get("page_number", 0),
                     "section": h.get("section", ""),
                     "bm25_score": round(float(h.get("bm25_score") or 0.0), 4)}
                    for h in direct_hits[:10]
                ]
                trace["tagged_chunk_top"] = [
                    {"doc_name": h.get("doc_name", ""), "page_number": h.get("page_number", 0),
                     "section": h.get("section", ""),
                     "bm25_score": round(float(h.get("bm25_score") or 0.0), 4),
                     "has_deadline": bool(h.get("has_deadline")), "has_modal": bool(h.get("has_modal"))}
                    for h in tagged_hits[:10]
                ]
                trace["timings_ms"]["chunk_direct"] = round(_now_ms() - t_cd, 1)

        # === Channel 3 — chunk-in-PPR (HippoRAG-2 Tier 1 structural recall) ====
        if self.use_chunk_ppr and ppr_seeds:
            t_cp = _now_ms() if TRACE_ENABLED else 0.0
            ppr_chunk_hits = self.store.search_chunks_by_ppr(ppr_seeds, top_k=self.top_k * 4)
            ppr_chunk_ids: list[str] = []
            for hit in ppr_chunk_hits:
                cid = hit.get("chunk_id", "") or ""
                if not cid:
                    continue
                ppr_chunk_ids.append(cid)
                if cid not in chunk_meta:
                    chunk_meta[cid] = _chunk_source_from_hit(
                        hit, "[graph-walk]", "ChunkPPR"
                    )
            channels.append(("chunk_ppr", _dedupe_preserve(ppr_chunk_ids), weights["chunk_ppr"]))

            if TRACE_ENABLED:
                trace["chunk_ppr_top"] = [
                    {"doc_name": h.get("doc_name", ""), "page_number": h.get("page_number", 0),
                     "section": h.get("section", ""),
                     "ppr_score": round(float(h.get("ppr_score") or 0.0), 6)}
                    for h in ppr_chunk_hits[:10]
                ]
                trace["timings_ms"]["chunk_ppr"] = round(_now_ms() - t_cp, 1)

        # === Chunk-level RRF fusion across channels ============================
        t_fuse = _now_ms() if TRACE_ENABLED else 0.0
        fused = _rrf_fuse_chunks(channels, k=60)
        candidates: list[GraphSource] = []
        for cid, fused_score, per_chan in fused:
            src = chunk_meta.get(cid)
            if src is None:
                continue
            src.score = fused_score
            candidates.append(src)
        if TRACE_ENABLED:
            trace["fused_chunk_top"] = [
                {"chunk_id": cid, "rrf_score": round(sc, 6), "channels": per_chan}
                for cid, sc, per_chan in fused[:10]
            ]
            trace["timings_ms"]["fuse"] = round(_now_ms() - t_fuse, 1)

        # === Per-doc diversification + cap (query-type aware) =================
        # Factual lookups usually have a single-sentence answer in ONE doc, and
        # aggressive per-doc capping was burying the exact-match chunk (e.g. the
        # lobbying "four times per year" sentence ranked #1 by direct BM25 but
        # was the 4th Faculty-Handbook chunk in fused order → capped out by the
        # 60% cap). So factual queries take the top-k fused chunks directly;
        # relational / multi-hop / balanced queries (which synthesise across
        # docs) keep the per-doc cap to prevent one-doc dominance.
        t_div = _now_ms() if TRACE_ENABLED else 0.0
        if qtype == "factual":
            sources = candidates[:self.top_k]
        else:
            sources = _diversify_by_doc(candidates, self.top_k)

        if self.metadata_boost:
            # RANK-based floor (metadata-boost, corpus 2 only). BM25 under-scores
            # short header/metadata chunks so a fixed score gate misses them; and
            # LlamaParse image-caption noise chunks often out-rank the real answer.
            # Fix: skip noise chunks and reserve a slot for the top *non-noise*
            # chunk-direct hit that clears a low floor, regardless of absolute score.
            for hit in direct_hits:
                cidN = hit.get("chunk_id", "") or ""
                scN = float(hit.get("bm25_score") or 0.0)
                if (
                    cidN
                    and scN >= METADATA_FLOOR_MIN_SCORE
                    and not _is_noise_chunk(hit.get("text", ""))
                    and cidN in chunk_meta
                    and cidN not in {s.chunk_id for s in sources}
                ):
                    sources = [chunk_meta[cidN]] + sources
                    sources = sources[:self.top_k]
                    if TRACE_ENABLED:
                        trace["metadata_floor_applied"] = {"chunk_id": cidN, "bm25_score": round(scN, 3)}
                    break
        else:
            # Direct-channel floor (Phase A retune, corpus-1 default — UNCHANGED):
            # guarantee the #1 chunk-direct BM25 hit a slot when its score is
            # confidently high and it was displaced by the correlated graph
            # channels / diversification. Recovers the TQ-036/073/074/078
            # relational/multi-hop regressions where the answer chunk ranked #1 in
            # direct BM25 but fell out of the fused top-K.
            if top_direct_hit:
                cid0 = top_direct_hit.get("chunk_id", "") or ""
                sc0 = float(top_direct_hit.get("bm25_score") or 0.0)
                if (
                    cid0
                    and sc0 >= DIRECT_FLOOR_MIN_SCORE
                    and cid0 in chunk_meta
                    and cid0 not in {s.chunk_id for s in sources}
                ):
                    # Reserve the exact-match chunk a slot at the front; drop the
                    # weakest fused source to stay within top_k.
                    sources = [chunk_meta[cid0]] + sources
                    sources = sources[:self.top_k]
                    if TRACE_ENABLED:
                        trace["direct_floor_applied"] = {"chunk_id": cid0, "bm25_score": round(sc0, 3)}
        if TRACE_ENABLED:
            trace["candidates_pre_diversify"] = len(candidates)
            trace["timings_ms"]["diversify"] = round(_now_ms() - t_div, 1)
            trace["final_sources"] = [
                {
                    "entity":      s.entity_name,
                    "type":        s.entity_type,
                    "doc_name":    s.doc_name,
                    "page_number": s.page_number,
                    "section":     s.section,
                    "chunk_id":    s.chunk_id,
                    "score":       round(s.score, 6),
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
