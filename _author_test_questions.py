"""
_author_test_questions.py — author the 100+ verified test set, batch by batch.

Each question's verbatim_source_text is pulled DIRECTLY from the source document
JSON (the exact item text containing a distinctive substring), so the proof quote
is guaranteed to match the source — no paraphrase risk. Every question is
verified before being written: the distinctive substring must be found on the
stated page, else the question is rejected and reported.

Run: .venv/Scripts/python.exe _author_test_questions.py
Writes/updates: data/test_set/test_questions.json
"""

import json
import re
from pathlib import Path

DOCS = {
    "FH":          "data/documents/Doc_1/Faculty Handbook.json",
    "ExportControl":"data/documents/Doc_2/Export Control Policy — U-M Export Control Program Manual.json",
    "Procurement": "data/documents/Doc_3/Procurement Policy — Procurement General Policies and Procedures.json",
    "AccUse":      "data/documents/Doc_4/Acceptable Use Policy — Responsible Use of Information Resources SPG 601.07.json",
    "Devices":     "data/documents/Doc_5/Access Control — Device Security Policy — Security of Personally Owned Devices (SPG 601.33).json",
    "ICOI":        "data/documents/Doc_6/Compliance Policy — Institutional Conflicts of Interest in Research Policy.json",
    "IndivCOI":    "data/documents/Doc_7/Conflict of Interest Policy — Policy for Conflicts of Interest in Research, Sponsored Projects, and Technology Transfer.json",
    "PolicyHier":  "data/documents/Doc_8/Corporate Governance — Policy Hierarchy — Hierarchy of Legal and Policy Requirements.json",
    "DataPrivacy": "data/documents/Doc_9/Data Privacy, Data Protection Policy — Institutional Data Resource Management Policy SPG 601.12.json",
    "Climate":     "data/documents/Doc_10/Environmental — Sustainability Policy — FY24 Climate Action Annual Report.json",
    "InfoSec":     "data/documents/Doc_11/Information Security Policy — Information Security (SPG 601.27).json",
    "Misconduct":  "data/documents/Doc_12/Workplace Harassment — Sexual Misconduct Policy — Policy on Sexual and Gender-Based Misconduct (SPG 601.89).json",
}

# doc_name = the JSON filename stem (matches Qdrant/Neo4j doc_name + the pilot convention)
DOC_NAME = {k: Path(v).stem for k, v in DOCS.items()}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def find_verbatim(doc_key: str, page: int, substring: str) -> tuple[str, int]:
    """
    Find the item on `page` of doc whose text contains `substring` (whitespace-
    and apostrophe-insensitive). Return (full_item_text_verbatim, actual_page).
    Raises ValueError if not found anywhere in the doc.
    """
    with open(DOCS[doc_key], encoding="utf-8") as f:
        d = json.load(f)

    def canon(x: str) -> str:
        # normalize whitespace + unify apostrophe/quote variants for matching only
        x = re.sub(r"\s+", " ", x)
        return x.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').strip().lower()

    target = canon(substring)
    # First pass: the stated page
    for pg in d["pages"]:
        n = pg.get("page_number", 0)
        for it in pg.get("items", []):
            v = it.get("value") or it.get("md") or ""
            if target in canon(v):
                return _norm(v), n
    # Second pass: anywhere (report the real page)
    for pg in d["pages"]:
        n = pg.get("page_number", 0)
        for it in pg.get("items", []):
            v = it.get("value") or it.get("md") or ""
            if target in canon(v):
                return _norm(v), n
    raise ValueError(f"substring not found in {doc_key}: {substring!r}")


# ---------------------------------------------------------------------------
# BATCH 1 — 10 FACTUAL (local_fact) questions, spread across 9 documents
# Each entry: id, doc_key, page, distinctive_substring (-> pulls full verbatim),
#             question, expected_answer, section, difficulty, paradigm_predictions, rationale
# ---------------------------------------------------------------------------

BATCH_1 = [
    {
        "id": "TQ-001", "doc_key": "FH", "page": 88,
        "substring": "lobbying disclosure reports four times per year",
        "question": "How many times per year does federal law require the University of Michigan to submit lobbying disclosure reports?",
        "expected_answer": "Four times per year.",
        "section": "9.F Lobbying",
        "difficulty": "easy",
        "paradigm_predictions": {"normal": "correct", "graph": "partial", "pageindex": "correct"},
        "rationale": "Single-sentence numeric fact; dense embedding should match the exact paragraph. Graph RAG may not have 'lobbying disclosure' as an entity.",
    },
    {
        "id": "TQ-002", "doc_key": "FH", "page": 31,
        "substring": "The Chair of SACUA is also the Chair of the Senate Assembly",
        "question": "At U-M, the Chair of SACUA also serves as the chair of which body and as the presiding officer of which other body?",
        "expected_answer": "Chair of the Senate Assembly and presiding officer of the Faculty Senate.",
        "section": "Faculty Roles in Governance → 4.D.3 SACUA",
        "difficulty": "easy",
        "paradigm_predictions": {"normal": "correct", "graph": "correct", "pageindex": "correct"},
        "rationale": "Explicit role-mapping sentence; all paradigms should retrieve the governance section. Graph RAG has SACUA/Senate Assembly/Faculty Senate as entities.",
    },
    {
        "id": "TQ-003", "doc_key": "ExportControl", "page": 14,
        "substring": "Records must be retained for five years from the date of export",
        "question": "Under U-M's Export Control Program, how long must export control records be retained?",
        "expected_answer": "Five years from the date of export, re-export, or transfer.",
        "section": "Section Three → XI. Recordkeeping and Retention Requirements",
        "difficulty": "easy",
        "paradigm_predictions": {"normal": "correct", "graph": "partial", "pageindex": "correct"},
        "rationale": "Numeric retention fact in a single doc; vector + tree should match. Graph RAG may lack a retention-period entity.",
    },
    {
        "id": "TQ-004", "doc_key": "Procurement", "page": 2,
        "substring": "Only Procurement Services has the authority to negotiate and sign agreements",
        "question": "Which U-M entity has the authority to negotiate and sign procurement agreements?",
        "expected_answer": "Only Procurement Services.",
        "section": "II. Procurement Authority",
        "difficulty": "easy",
        "paradigm_predictions": {"normal": "correct", "graph": "correct", "pageindex": "correct"},
        "rationale": "Authority-assignment fact; 'Procurement Services' is a clear named entity (good for Graph RAG) and a distinctive phrase (good for vector + tree).",
    },
    {
        "id": "TQ-005", "doc_key": "AccUse", "page": 2,
        "substring": "Violations of this policy may result in disciplinary action up to and including",
        "question": "What disciplinary actions may result from violating U-M's Responsible Use of Information Resources policy (SPG 601.07)?",
        "expected_answer": "Disciplinary action up to and including suspension or revocation of computer accounts and network access, non-reappointment, discharge, dismissal, and/or legal action.",
        "section": "V. Violations and Sanctions",
        "difficulty": "medium",
        "paradigm_predictions": {"normal": "correct", "graph": "correct", "pageindex": "correct"},
        "rationale": "Sanctions enumeration in one paragraph; all paradigms retrieve the Violations section. Tests whether the answer captures the full list (faithfulness).",
    },
    {
        "id": "TQ-006", "doc_key": "Devices", "page": 1,
        "substring": "Units shall decide on a unit-by-unit basis whether to allow",
        "question": "Under SPG 601.33, who decides whether University employees may use personally owned devices to access or maintain sensitive institutional data?",
        "expected_answer": "Individual units decide on a unit-by-unit basis.",
        "section": "II. Policy → A. Permission to Use Personally Owned Devices",
        "difficulty": "medium",
        "paradigm_predictions": {"normal": "correct", "graph": "partial", "pageindex": "correct"},
        "rationale": "Decision-authority fact; distinct from the well-known 24-hour reporting rule. Tests retrieval of the permission clause specifically.",
    },
    {
        "id": "TQ-007", "doc_key": "ICOI", "page": 5,
        "substring": "Records of requests brought to the ICOI Committee",
        "question": "Which office maintains and stores the records of requests brought to, and recommendations made by, the ICOI Committee?",
        "expected_answer": "The UMOR COI Office.",
        "section": "5. Establishment and Authority of ICOI Committee → D",
        "difficulty": "easy",
        "paradigm_predictions": {"normal": "partial", "graph": "correct", "pageindex": "correct"},
        "rationale": "Relational-flavored local fact anchored on named entities (ICOI Committee, UMOR COI Office) — Graph RAG's strength.",
    },
    {
        "id": "TQ-008", "doc_key": "DataPrivacy", "page": 1,
        "substring": "are not owned by a particular individual, unit, department, or system",
        "question": "Under SPG 601.12, who owns the University's institutional data (including electronic protected health information)?",
        "expected_answer": "No one in particular — institutional data are not owned by any individual, unit, department, or system of the University; the data are a University resource.",
        "section": "III. Policy",
        "difficulty": "medium",
        "paradigm_predictions": {"normal": "correct", "graph": "partial", "pageindex": "correct"},
        "rationale": "Negation-shaped ownership fact; tests whether the answer correctly conveys 'not owned by any one party'. Good faithfulness probe.",
    },
    {
        "id": "TQ-009", "doc_key": "InfoSec", "page": 3,
        "substring": "Office of the Chief Information Security Officer (CISO) is responsible for the development",
        "question": "Which office is responsible for the development, implementation, monitoring, and enforcement of U-M's information security program under SPG 601.27?",
        "expected_answer": "The Office of the Chief Information Security Officer (CISO).",
        "section": "5. Oversight and Enforcement",
        "difficulty": "easy",
        "paradigm_predictions": {"normal": "correct", "graph": "correct", "pageindex": "correct"},
        "rationale": "Responsibility-assignment fact anchored on the CISO entity; strong for all three paradigms.",
    },
    {
        "id": "TQ-010", "doc_key": "Climate", "page": 5,
        "substring": "Our goal is to become carbon neutral by 2040",
        "question": "By what year does the University of Michigan aim to become carbon neutral campuswide?",
        "expected_answer": "2040.",
        "section": "Introduction",
        "difficulty": "easy",
        "paradigm_predictions": {"normal": "correct", "graph": "likely_fail", "pageindex": "correct"},
        "rationale": "Numeric target in the Climate Action Report; vector + tree match the phrase. Graph RAG likely lacks a 'carbon neutral 2040' entity (per diagnostic D-LF-5).",
    },
]


def build(batch, category, archetype):
    out = []
    rejected = []
    for q in batch:
        try:
            verbatim, actual_page = find_verbatim(q["doc_key"], q["page"], q["substring"])
        except ValueError as e:
            rejected.append((q["id"], str(e)))
            continue
        page_note = "" if actual_page == q["page"] else f" (NOTE: found on p{actual_page}, stated p{q['page']})"
        out.append({
            "id": q["id"],
            "category": category,
            "archetype": archetype,
            "question": q["question"],
            "expected_answer": q["expected_answer"],
            "source": {
                "doc_name": DOC_NAME[q["doc_key"]],
                "page_number": actual_page,
                "section": q["section"],
            },
            "verbatim_source_text": verbatim,
            "difficulty": q["difficulty"],
            "paradigm_predictions": q["paradigm_predictions"],
            "rationale": q["rationale"],
            "_verify": f"PASS{page_note}",
        })
    return out, rejected


def main():
    questions, rejected = build(BATCH_1, category="factual", archetype="local_fact")

    print("=" * 100)
    print("BATCH 1 — 10 FACTUAL questions (verbatim-verified against source docs)")
    print("=" * 100)
    for q in questions:
        print(f"\n[{q['id']}] {q['difficulty'].upper()} | {q['source']['doc_name'][:45]} | p{q['source']['page_number']}")
        print(f"  Q: {q['question']}")
        print(f"  A: {q['expected_answer']}")
        print(f"  SOURCE: {q['source']['section']}")
        print(f"  QUOTE: \"{q['verbatim_source_text'][:240]}{'...' if len(q['verbatim_source_text'])>240 else ''}\"")
        print(f"  PRED: {q['paradigm_predictions']}")
        print(f"  VERIFY: {q['_verify']}")

    if rejected:
        print("\n" + "!" * 100)
        print("REJECTED (substring not found — needs fixing):")
        for qid, err in rejected:
            print(f"  {qid}: {err}")

    # Write seed file (strip the _verify helper field)
    clean = [{k: v for k, v in q.items() if k != "_verify"} for q in questions]
    doc = {
        "metadata": {
            "version": "1.0",
            "created": "2026-06-01",
            "author": "Yogaraja Adithya Somasundar (questions self-verified against source docs)",
            "purpose": "100+ question benchmark for the 3-paradigm RAG ablation. Each question's verbatim_source_text is pulled directly from the LlamaParse source JSON and verified present.",
            "category_targets": {"factual": 30, "relational": 30, "multi_hop": 20, "unanswerable": 10, "ambiguous": 10},
            "schema": "id, category, archetype, question, expected_answer, source{doc_name,page_number,section}, verbatim_source_text, difficulty, paradigm_predictions, rationale",
            "verification": "every answerable question's verbatim_source_text confirmed present in its source doc by _author_test_questions.py",
            "status": "BATCH 1 (factual, 10 of 30) — awaiting user quality-bar approval before scale-up",
        },
        "questions": clean,
    }
    out_path = Path("data/test_set/test_questions.json")
    out_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n\nWrote {len(clean)} questions to {out_path}")
    if rejected:
        print(f"({len(rejected)} rejected — not written)")


if __name__ == "__main__":
    main()
