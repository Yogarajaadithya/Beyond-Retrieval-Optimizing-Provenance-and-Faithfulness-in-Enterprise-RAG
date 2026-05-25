# Hybrid Graph + Vector Retrieval

**Tags**: #future-work

## Definition

**Hybrid graph + vector retrieval** is a production-grade pattern that combines a knowledge graph (for entity routing) with vector retrieval (for chunk text) at query time. Rather than choosing between [[Graph-RAG-Paradigm]] and [[Vector-RAG-Paradigm]], a hybrid system uses graph traversal to identify *which* docs/sections are relevant, then uses vector retrieval to surface the actual chunks of text.

It is the **dominant production pattern** for multi-doc RAG at scale (per [[Graph-RAG-At-Scale-Research-2026-05-13]]) and is what every surveyed system (Microsoft GraphRAG, AWS GraphRAG Toolkit, LightRAG, RAGulating Compliance) actually does.

## Three common patterns

### Vector-first then graph-expand

```
1. Vector search ranks top-K chunks
2. For each chunk, traverse 0–2 hops in the graph to attach related entities
3. Return chunks + structural context to LLM
```

Reference: Bratanic's "Enhancing the Accuracy of RAG Applications With Knowledge Graphs" (LangChain blog); neo4j's `Neo4jVector.from_existing_index(..., retrieval_query=...)` pattern. Robust for body-text-rule retrieval: vector finds the right chunk, graph adds context.

### Parallel graph + vector with RRF fusion

```
1. Run graph retrieval (entity-anchored) AND vector retrieval (dense + sparse) in parallel
2. Merge rankings via Reciprocal Rank Fusion
3. Top-K from merged ranking → LLM
```

Reference: neo4j's `HybridRetriever`; Anthropic's "Contextual Retrieval" (Sept 2024) reports BM25-style sparse retrieval reduces top-20 failure rate by 49% when combined with contextual embeddings, 67% when combined with reranking. **Most robust pattern** for exact-phrase queries that pure dense embeddings often miss.

### Graph-first then vector-fallback

```
1. Run graph retrieval (Text2Cypher or keyword search)
2. If empty or low-confidence, fall back to vector retrieval
3. Use graph result if available, otherwise vector
```

Reference: LlamaIndex's `PropertyGraphIndex` default; `LLMSynonymRetriever` + `VectorContextRetriever`. Sensible default but brittle when graph queries fail silently.

## Why we're NOT adopting this as the primary fix

The thesis is fundamentally a **comparison of three paradigms**: [[Vector-RAG-Paradigm]] vs [[Graph-RAG-Paradigm]] vs [[PageIndex-Paradigm]]. Adding hybrid retrieval to "Graph RAG" would collapse the Graph arm into Vector RAG, forfeiting the comparative structure.

Per [[Graph-RAG-At-Scale-Research-2026-05-13]] verdict on Option C:

> "Operationally what every production system already does and is exactly what the thesis is comparing; recommending it would collapse the Graph RAG arm into the Vector RAG arm and forfeit the thesis's comparative structure."

## When hybrid retrieval IS the right answer

Despite not being the primary fix, hybrid retrieval may still appear in the thesis in three ways:

1. **As a 4th comparator**: "Hybrid Graph + Vector" added alongside the three pure paradigms. Shows the production reality and quantifies the gain over pure Graph RAG.
2. **As an ablation**: "What happens if you add a vector channel to Graph RAG?" — measures recovery of failed queries.
3. **In Future Work / Discussion**: "Production deployments should use hybrid retrieval. Our paradigm comparison establishes when each pure paradigm is the right choice, informing the design of hybrid systems."

## Comparison on the 2/3-vote query

Per the deep research:

| Pattern | 2/3-vote query result |
|---|---|
| Pure Graph RAG (current) | **Fails** — provenance collapse + body-text rule limitation |
| Vector-first + graph-expand | Succeeds — dense ranks Doc 3 page 3 chunk first; graph adds Board-of-Regents context |
| Parallel + RRF (vector + BM25 + graph) | **Most robust** — BM25 hits "2/3 vote" (rare phrase), dense hits semantics, graph adds entities |
| Graph-first + vector-fallback | Succeeds — graph empty for this query, vector fallback recovers chunk |
| Pure Vector RAG | Succeeds — chunk-based retrieval finds the rule directly |
| Pure PageIndex | Succeeds — tree-walk navigates to Procurement → COI section |

## Implementation cost (if we did this)

~1 day. Qdrant is already wired in for chunk enrichment ([[Chunk-Enrichment]]); the change would be to fire both graph AND vector retrieval in parallel from `query.py` and merge via RRF.

## Citations

- [[Anthropic-2024-Contextual-Retrieval]] — sept 2024 blog reporting 49–67% recall gains from hybrid
- [[Sarmah-2024-HybridRAG]] — academic statement of the pattern on financial documents
- Han et al., "A Systematic Evaluation of Graph and Hybrid RAG" (arXiv:2502.11371, 2025) — confirms across QA benchmarks
- Xiang et al., GraphRAG-Bench (arXiv:2506.05690, 2025) — "When to use Graphs in RAG" — empirical evidence pure Graph RAG underperforms vanilla RAG on single-chunk-lookup queries

## Related concepts

- [[Vector-RAG-Paradigm]] — the vector half
- [[Graph-RAG-Paradigm]] — the graph half
- [[Lexical-Graph-Schema]] — orthogonal fix focused on the graph structure
- [[Body-Text-Rule-Limitation]] — the problem hybrid retrieval most cleanly solves

## See also

- Decision: not adopted as primary fix per [[2026-05-13_lexical-graph-rework-option-b]] — see Option C considerations in the deep research
- Future work: may appear as 4th comparator or ablation in the thesis Discussion chapter
- Research: [[Graph-RAG-At-Scale-Research-2026-05-13]] §Q4
