"""
entity_extractor.py — Extract entities and relationships from document pages
using GPT-5.4 (Azure OpenAI). Each entity and relationship carries full
provenance metadata: doc_name, page_number, section, text_span.
"""

import os
import json
import re
from typing import Any
from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
)

DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

SYSTEM_PROMPT = """You are a knowledge graph builder for enterprise policy and compliance documents.
Your job is to extract structured entities and relationships from the provided text.
Always return valid JSON only — no explanation, no markdown, just raw JSON."""

USER_PROMPT_TEMPLATE = """Extract all meaningful entities and relationships from the text below.

ENTITY TYPES (use one of these, or another short type if clearly appropriate for this document):
- Role         → job titles and positions (e.g., "Dean", "Department Chair", "Provost")
- Department   → academic/administrative units, offices, schools
- Policy       → rules, regulations, procedures (e.g., "Leave Policy", "Tenure Policy")
- Benefit      → allowances, insurance, compensation
- Process      → workflows, steps, procedures
- Requirement  → eligibility criteria, conditions
- Committee    → governance bodies
- Duration     → time periods
- Organization → external or internal organizations (e.g., "University of Michigan", "AAUP")
- Regulation   → laws, statutes, codes (e.g., "EAR", "ITAR", "FERPA")
- License      → permits, certifications, authorizations
- Country      → nation-states, jurisdictions
- (other concise type if the entity clearly does not fit the above)

RELATIONSHIP TYPES (use short, precise labels — coin new ones if needed):
- "approved by"       → who approves something
- "administered by"   → who manages/runs something
- "eligible for"      → who qualifies for a benefit
- "requires"          → prerequisite or condition
- "part of"           → membership or inclusion
- "governed by"       → what rule applies
- "reviewed by"       → oversight or evaluation
- "reports to"        → organizational hierarchy
- "defined in"        → where something is documented
- "lasts"             → duration of something
- "restricted by"     → constraint or limitation
- "issued by"         → who grants/issues a license, permit, etc.
- "applies to"        → who/what is subject to a rule
- (other clear, short verb phrase if appropriate)

Return ONLY this JSON structure:
{
  "entities": [
    {"name": "exact entity name", "type": "Role|Department|Policy|Benefit|Process|Requirement|Committee|Duration|Organization", "text_span": "exact phrase copied from the text"}
  ],
  "relationships": [
    {"source": "entity name", "target": "entity name", "relation": "relationship label", "text_span": "exact phrase copied from the text"}
  ]
}

Rules:
- Entity names must be concise but specific (not just "faculty" — use "Tenured Faculty" if that's what the text says)
- text_span must be a verbatim substring from the text below
- Only extract what is explicitly stated in the text — no inference
- source and target in relationships must exist in the entities list
- Skip empty sections or pure table-of-contents pages (return empty lists)

TEXT:
"""


def _extract_page_text(page: dict[str, Any]) -> tuple[str, str]:
    """
    Extract plain text and the first section heading from a page dict.
    Returns (full_text, section_heading).
    """
    texts: list[str] = []
    section = ""
    for item in page.get("items", []):
        item_type = item.get("type", "")
        val = item.get("value") or item.get("md", "")
        if not val:
            continue
        if item_type == "heading" and not section:
            section = val.strip()
        texts.append(val.strip())
    return "\n".join(texts), section


def _call_gpt(text: str, page_number: int, doc_context: str = "") -> dict[str, list]:
    """Call GPT-5.4 and parse the JSON response robustly."""
    user_content = USER_PROMPT_TEMPLATE + text
    if doc_context:
        user_content = f"Document context: {doc_context}\n\n" + user_content
    try:
        response = client.chat.completions.create(
            model=DEPLOYMENT,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            temperature=0,
            max_completion_tokens=8000,
        )
        raw = response.choices[0].message.content.strip()

        # Strip markdown code fences
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        # Extract the JSON object in case the model added prose
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            print(f"  [WARN] Page {page_number}: No JSON object in response")
            return {"entities": [], "relationships": []}

        return json.loads(match.group(0))

    except json.JSONDecodeError as e:
        print(f"  [WARN] Page {page_number}: JSON parse error — {e}")
        return {"entities": [], "relationships": []}
    except Exception as e:
        print(f"  [WARN] Page {page_number}: GPT call failed — {e}")
        return {"entities": [], "relationships": []}


def _normalize_name(name: str) -> str:
    """
    Light normalization: strip articles, lowercase for dedup comparison.
    Preserves original casing for display.
    """
    return name.strip().rstrip("s").lower()  # basic stemming to reduce duplicates


def extract_from_page(
    page: dict[str, Any],
    doc_name: str,
    doc_context: str = "",
) -> dict[str, list[dict]]:
    """
    Extract entities and relationships from a single page using GPT-5.4.
    Returns dict with 'entities' and 'relationships' carrying full provenance.
    """
    page_number = page.get("page_number", 0)
    text, section = _extract_page_text(page)

    # Skip nearly empty pages (TOC entries, blank pages)
    if len(text.strip()) < 80:
        return {"entities": [], "relationships": []}

    # Truncate very long pages to avoid token overflow
    text = text[:12000]

    parsed = _call_gpt(text, page_number, doc_context=doc_context)

    # Build a set of valid entity names for relationship validation
    valid_names: set[str] = set()

    entities: list[dict] = []
    for ent in parsed.get("entities", []):
        name = (ent.get("name") or ent.get("text", "")).strip()
        ent_type = ent.get("type", "Unknown").strip()
        text_span = ent.get("text_span", "").strip()

        if not name or len(name) < 2:
            continue

        valid_names.add(name)
        entities.append({
            "name": name,
            "type": ent_type,
            "doc_name": doc_name,
            "page_number": page_number,
            "section": section,
            "text_span": text_span,
        })

    relationships: list[dict] = []
    for rel in parsed.get("relationships", []):
        source = rel.get("source", "").strip()
        target = rel.get("target", "").strip()
        relation = rel.get("relation", "related to").strip()
        text_span = rel.get("text_span", "").strip()

        if not source or not target:
            continue

        # Both endpoints must exist in the extracted entities
        if source not in valid_names or target not in valid_names:
            continue

        relationships.append({
            "source": source,
            "target": target,
            "relation": relation,
            "doc_name": doc_name,
            "page_number": page_number,
            "section": section,
            "text_span": text_span,
        })

    return {"entities": entities, "relationships": relationships}


def extract_from_document(
    json_path: str,
    doc_name: str,
    page_limit: int | None = None,
    doc_context: str = "",
) -> dict[str, list[dict]]:
    """
    Extract all entities and relationships from a LlamaParse JSON document.
    Returns combined dict with all entities and relationships across all pages.
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    pages = data.get("pages", [])
    if page_limit:
        pages = pages[:page_limit]

    all_entities: list[dict] = []
    all_relationships: list[dict] = []

    total = len(pages)
    print(f"Extracting entities from {total} pages using GPT-5.4...")
    if doc_context:
        print(f"Doc context: {doc_context[:100]}{'...' if len(doc_context) > 100 else ''}")
    print("-" * 50)

    for i, page in enumerate(pages):
        page_number = page.get("page_number", i + 1)
        print(f"  Page {page_number:>3}/{total}...", end=" ", flush=True)

        result = extract_from_page(page, doc_name, doc_context=doc_context)
        ents = result["entities"]
        rels = result["relationships"]

        all_entities.extend(ents)
        all_relationships.extend(rels)
        print(f"{len(ents):>2} entities, {len(rels):>2} relationships")

    print("-" * 50)
    print(f"Total: {len(all_entities)} entities, {len(all_relationships)} relationships")
    return {"entities": all_entities, "relationships": all_relationships}
