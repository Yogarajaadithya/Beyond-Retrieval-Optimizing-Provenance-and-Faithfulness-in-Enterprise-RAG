# Entity Extractor (Implementation)

**Tags**: #implementation #multi-doc

## Overview

The entity extractor reads LlamaParse JSON pages, calls GPT-5.4 with a structured prompt, and returns extracted entities and relationships with full provenance metadata. It's the **most LLM-cost-heavy** part of Graph RAG ingestion.

Main file: [`src/graph_rag/entity_extractor.py`](../../src/graph_rag/entity_extractor.py).

## Prompt design (Level-2 / current)

After [[2026-05-11_doc-aware-extraction-prompt]]:

### SYSTEM_PROMPT (generalized)

```
You are a knowledge graph builder for enterprise policy and compliance documents.
Your job is to extract structured entities and relationships from the provided text.
Always return valid JSON only — no explanation, no markdown, just raw JSON.
```

### USER_PROMPT_TEMPLATE (with loosened taxonomy)

```
Extract all meaningful entities and relationships from the text below.

ENTITY TYPES (use one of these, or another short type if clearly appropriate for this document):
- Role         → job titles and positions (e.g., "Dean", "Department Chair", "Provost")
- Department   → academic/administrative units, offices, schools
- Policy       → rules, regulations, procedures (e.g., "Leave Policy")
- Benefit      → allowances, insurance, compensation
- Process      → workflows, steps, procedures
- Requirement  → eligibility criteria, conditions
- Committee    → governance bodies
- Duration     → time periods
- Organization → external or internal organizations
- Regulation   → laws, statutes, codes (e.g., "EAR", "ITAR", "FERPA")
- License      → permits, certifications, authorizations
- Country      → nation-states, jurisdictions
- (other concise type if the entity clearly does not fit the above)

RELATIONSHIP TYPES (use short, precise labels — coin new ones if needed):
- "approved by", "administered by", "eligible for", "requires", "part of"
- "governed by", "reviewed by", "reports to", "defined in", "lasts"
- "restricted by", "issued by", "applies to"
- (other clear, short verb phrase if appropriate)

Return ONLY this JSON structure:
{
  "entities": [
    {"name": "...", "type": "...", "text_span": "exact phrase copied from the text"}
  ],
  "relationships": [
    {"source": "...", "target": "...", "relation": "...", "text_span": "exact phrase"}
  ]
}

Rules:
- Entity names must be concise but specific
- text_span must be a verbatim substring from the text below
- Only extract what is explicitly stated in the text — no inference
- source and target in relationships must exist in the entities list
- Skip empty sections (return empty lists)

TEXT:
{page text}
```

### Optional doc_context prefix

When `doc_context` is non-empty, prepended to the prompt:

```
Document context: {doc_context}

{user_prompt_template}{text}
```

Example doc_context for Procurement Policy:

> "University Procurement Policy covering procurement authority, purchasing with sponsored funds, ethical conduct (conflicts of interest, gratuities, confidentiality), financial controls, IT security, taxes, donations, and the procure-to-pay process."

This steers GPT-5.4 toward domain-appropriate entities.

## Token caps (Level-2)

Per [[2026-05-11_bump-token-caps-for-quality]]:

```python
response = client.chat.completions.create(
    model=DEPLOYMENT,
    messages=[...],
    temperature=0,
    max_completion_tokens=8000,   # was 2000; truncation eliminated
)
```

Input cap (per page):

```python
text = text[:12000]  # was 3500; dense pages now fully read
```

## Page-level flow

```python
def extract_from_page(page, doc_name, doc_context=""):
    page_number = page.get("page_number", 0)
    text, section = _extract_page_text(page)
    
    if len(text.strip()) < 80:
        return {"entities": [], "relationships": []}  # skip near-empty pages
    
    text = text[:12000]  # truncate dense pages
    parsed = _call_gpt(text, page_number, doc_context=doc_context)
    
    # Validate: entity names must be ≥ 2 chars; relationships must reference valid entity names
    valid_names = set()
    entities = []
    for ent in parsed.get("entities", []):
        name = ent.get("name", "").strip()
        if not name or len(name) < 2:
            continue
        valid_names.add(name)
        entities.append({
            "name": name,
            "type": ent.get("type", "Unknown").strip(),
            "doc_name": doc_name,
            "page_number": page_number,
            "section": section,
            "text_span": ent.get("text_span", "").strip(),
        })
    
    relationships = []
    for rel in parsed.get("relationships", []):
        source = rel.get("source", "").strip()
        target = rel.get("target", "").strip()
        if not source or not target:
            continue
        if source not in valid_names or target not in valid_names:
            continue  # both endpoints must be in extracted entities
        relationships.append({...})
    
    return {"entities": entities, "relationships": relationships}
```

Key validation:
- Entity names < 2 chars dropped
- Relationships referencing non-extracted entities dropped (prevents dangling edges)

## Robust JSON parsing

```python
def _call_gpt(text, page_number, doc_context=""):
    response = client.chat.completions.create(...)
    raw = response.choices[0].message.content.strip()
    
    # Strip markdown code fences (sometimes model adds them despite instructions)
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    
    # Extract the JSON object in case the model added prose
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return {"entities": [], "relationships": []}  # graceful failure
    
    return json.loads(match.group(0))
```

Falls back to empty extraction if JSON parsing fails (rare with current token caps).

## Document-level orchestration

```python
def extract_from_document(json_path, doc_name, page_limit=None, doc_context=""):
    with open(json_path) as f:
        data = json.load(f)
    pages = data.get("pages", [])
    if page_limit:
        pages = pages[:page_limit]
    
    all_entities = []
    all_relationships = []
    for i, page in enumerate(pages):
        result = extract_from_page(page, doc_name, doc_context=doc_context)
        all_entities.extend(result["entities"])
        all_relationships.extend(result["relationships"])
    
    return {"entities": all_entities, "relationships": all_relationships}
```

Sequential page-by-page processing. Per-page progress printed to stdout for monitoring.

## CLI hooks (via ingest_graph.py)

The [`ingest_graph.py`](../../ingest_graph.py) script orchestrates: read JSON → call `extract_from_document` → upsert into Neo4j. CLI flags: `--input`, `--doc-name`, `--doc-context`, `--yes`, `--force`.

## Cost characteristics

Per page:
- ~1 GPT-5.4 call
- Input tokens: ~500–3000 (depending on page density, max 12000 chars)
- Output tokens: ~500–6000 (depending on entity count, max 8000)
- Cost per page: ~$0.01–0.05

Total per doc:
- Faculty Handbook (145 pages): ~$2.50 = 145 pages × $0.017 average
- Export Control Policy (25 pages): ~$0.50
- Procurement Policy (13 pages): ~$0.30

Total Doc 1 + Doc 2 + Doc 3 entity extraction: roughly **$3–5** in OpenAI charges.

## Known dead code

`_normalize_name(name)` is defined but never called. Flagged in upgrade.md but not removed (per [guidelines_claude.md](../../guidelines_claude.md) Rule #3: "If you notice unrelated dead code, mention it — don't delete it.").

## Related concepts

- [[Graph-RAG-Paradigm]]
- [[LlamaParse-As-Provenance-Source]] (input source)
- [[Body-Text-Rule-Limitation]] (paradigm-level limit visible in extraction output)

## See also

- Decision: [[2026-05-11_doc-aware-extraction-prompt]]
- Decision: [[2026-05-11_bump-token-caps-for-quality]]
- Implementation: [[Graph-RAG-Pipeline]]
- Finding: [[2026-05-11_graph-rag-doc-1-reingested]] (3× richer extraction)
