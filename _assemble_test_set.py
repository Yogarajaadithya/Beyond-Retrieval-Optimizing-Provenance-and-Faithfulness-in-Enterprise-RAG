"""
_assemble_test_set.py — verify authored candidates against the real corpus and
assemble the final 100-question test set.

Verification rules:
  - Answerable (single anchor): the `substring` must be found in doc_key on its page.
    The FULL containing item text is pulled as verbatim_source_text.
  - Multi-hop / cross-doc (two anchors): BOTH substrings must verify; verbatim_source_text
    holds both quotes; a second source is recorded.
  - Unanswerable: each absence_keyword is checked against the WHOLE corpus; the
    question is accepted only if the topic is genuinely absent (no keyword appears,
    or only as an incidental mention). If a keyword is common, the question is
    rejected as not-truly-unanswerable.

Targets (with 10 batch-1 factual already written): factual 30, relational 30,
multi_hop 20, unanswerable 10, ambiguous 10 = 100.

Writes data/test_set/test_questions.json (full set) and prints a verification report.
"""

import json
import re
from pathlib import Path
from collections import Counter, defaultdict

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
DOC_NAME = {k: Path(v).stem for k, v in DOCS.items()}

TARGETS = {"factual": 30, "relational": 30, "multi_hop": 20, "unanswerable": 10, "ambiguous": 10}


def canon(x: str) -> str:
    x = re.sub(r"\s+", " ", x)
    return (x.replace("’", "'").replace("‘", "'")
             .replace("“", '"').replace("”", '"')
             .replace("–", "-").replace("—", "-")
             .strip().lower())


_doc_cache = {}
def load_doc(doc_key):
    if doc_key not in _doc_cache:
        with open(DOCS[doc_key], encoding="utf-8") as f:
            _doc_cache[doc_key] = json.load(f)
    return _doc_cache[doc_key]


def find_verbatim(doc_key, page, substring):
    """Return (full_item_text, actual_page) or (None, None) if not found."""
    if doc_key not in DOCS:
        return None, None
    d = load_doc(doc_key)
    target = canon(substring)
    # stated page first
    for pg in d["pages"]:
        if pg.get("page_number") == page:
            for it in pg.get("items", []):
                v = it.get("value") or it.get("md") or ""
                if target in canon(v):
                    return re.sub(r"\s+", " ", v).strip(), page
    # anywhere
    for pg in d["pages"]:
        for it in pg.get("items", []):
            v = it.get("value") or it.get("md") or ""
            if target in canon(v):
                return re.sub(r"\s+", " ", v).strip(), pg.get("page_number")
    return None, None


# Build the whole-corpus canon text once (for unanswerable absence checks)
_corpus = None
def corpus_text():
    global _corpus
    if _corpus is None:
        chunks = []
        for k in DOCS:
            d = load_doc(k)
            for pg in d["pages"]:
                for it in pg.get("items", []):
                    v = it.get("value") or it.get("md") or ""
                    if v.strip():
                        chunks.append(v)
        _corpus = canon(" ".join(chunks))
    return _corpus


def verify_absence(keywords):
    """Return (is_absent, hits) — is_absent True if NO keyword appears as a phrase in corpus."""
    c = corpus_text()
    hits = []
    for kw in keywords:
        if canon(kw) in c:
            hits.append(kw)
    return (len(hits) == 0), hits


def main():
    cands = json.loads(Path("data/test_set/_authored_candidates.json").read_text(encoding="utf-8"))
    batch1 = json.loads(Path("data/test_set/test_questions.json").read_text(encoding="utf-8"))["questions"]

    verified = defaultdict(list)   # category -> list of assembled question dicts
    rejected = []

    for c in cands:
        cat = c["category"]
        if cat == "unanswerable":
            is_absent, hits = verify_absence(c.get("absence_keywords", []))
            if not is_absent:
                rejected.append((cat, c["question"][:70], f"absence FAILED — keyword(s) present: {hits}"))
                continue
            verified[cat].append({
                "category": "unanswerable", "archetype": "unanswerable",
                "question": c["question"],
                "expected_answer": c["expected_answer"],
                "source": {"doc_name": "NONE (not in corpus)", "page_number": 0, "section": "n/a"},
                "verbatim_source_text": "",
                "absence_keywords_checked": c.get("absence_keywords", []),
                "difficulty": c["difficulty"],
                "paradigm_predictions": c["paradigm_predictions"],
                "rationale": c["rationale"],
            })
            continue

        # answerable — verify primary anchor
        v1, p1 = find_verbatim(c["doc_key"], c["page"], c["substring"])
        if v1 is None:
            rejected.append((cat, c["question"][:70], f"primary anchor not found in {c['doc_key']} p{c['page']}"))
            continue

        q = {
            "category": cat, "archetype": c["archetype"],
            "question": c["question"],
            "expected_answer": c["expected_answer"],
            "source": {"doc_name": DOC_NAME[c["doc_key"]], "page_number": p1, "section": c["section"]},
            "verbatim_source_text": v1,
            "difficulty": c["difficulty"],
            "paradigm_predictions": c["paradigm_predictions"],
            "rationale": c["rationale"],
        }

        # second anchor if present
        s2 = (c.get("substring2") or "").strip()
        if s2:
            dk2 = c.get("doc_key2", "")
            v2, p2 = find_verbatim(dk2, c.get("page2", 0), s2)
            if v2 is None:
                rejected.append((cat, c["question"][:70], f"SECOND anchor not found in {dk2} p{c.get('page2')}"))
                continue
            q["source_secondary"] = {"doc_name": DOC_NAME.get(dk2, dk2), "page_number": p2}
            q["verbatim_source_text"] = f"[{DOC_NAME[c['doc_key']]} p{p1}] {v1}\n\n[{DOC_NAME.get(dk2,dk2)} p{p2}] {v2}"

        verified[cat].append(q)

    # ---- assemble final set: batch1 + verified, hitting targets ----
    final = list(batch1)  # 10 factual already
    counts = Counter(b["category"] for b in batch1)

    # how many more per category
    need = {cat: TARGETS[cat] - counts.get(cat, 0) for cat in TARGETS}

    # prefer difficulty + doc spread within each category
    for cat in TARGETS:
        pool = verified.get(cat, [])
        # sort: easy/medium/hard mix by interleaving; here just keep order but dedupe by question
        seen_q = set()
        picked = []
        # try to spread docs
        by_doc = defaultdict(list)
        for q in pool:
            by_doc[q["source"]["doc_name"]].append(q)
        # round-robin across docs for variety
        while len(picked) < need[cat] and any(by_doc.values()):
            for doc in list(by_doc.keys()):
                if not by_doc[doc]:
                    continue
                q = by_doc[doc].pop(0)
                if q["question"] in seen_q:
                    continue
                seen_q.add(q["question"])
                picked.append(q)
                if len(picked) >= need[cat]:
                    break
        final.extend(picked[:need[cat]])

    # assign sequential IDs by category order
    order = {"factual":0,"relational":1,"multi_hop":2,"ambiguous":3,"unanswerable":4}
    final.sort(key=lambda q: order.get(q["category"], 9))
    for i, q in enumerate(final, 1):
        q["id"] = f"TQ-{i:03d}"

    # ---- report ----
    print("=" * 90)
    print("VERIFICATION + ASSEMBLY REPORT")
    print("=" * 90)
    print(f"Candidates processed: {len(cands)}")
    print(f"Rejected: {len(rejected)}")
    fc = Counter(q["category"] for q in final)
    print(f"\nFinal set: {len(final)} questions")
    for cat in TARGETS:
        print(f"  {cat:<14} {fc.get(cat,0):>3} / target {TARGETS[cat]}  (verified pool had {len(verified.get(cat,[]))})")
    print(f"\nDifficulty: {dict(Counter(q['difficulty'] for q in final))}")
    docspread = Counter(q['source']['doc_name'][:30] for q in final if q['source']['doc_name'] != 'NONE (not in corpus)')
    print(f"\nDoc spread (answerable):")
    for doc, n in docspread.most_common():
        print(f"  {n:>3}  {doc}")

    if rejected:
        print(f"\n--- REJECTED ({len(rejected)}) ---")
        for cat, qtext, reason in rejected:
            print(f"  [{cat}] {qtext}... — {reason}")

    # write
    doc = {
        "metadata": {
            "version": "1.0",
            "created": "2026-06-01",
            "author": "Yogaraja Adithya Somasundar",
            "purpose": "100-question verified benchmark for the 3-paradigm RAG ablation. Answerable questions: verbatim_source_text pulled directly from source docs and confirmed present. Unanswerable questions: absence confirmed against the whole corpus.",
            "category_targets": TARGETS,
            "schema": "id, category, archetype, question, expected_answer, source{doc_name,page_number,section}, [source_secondary], verbatim_source_text, difficulty, paradigm_predictions, rationale",
            "verification": "every answerable anchor verified in-doc; every unanswerable verified absent from corpus, by _assemble_test_set.py",
            "final_count": len(final),
            "category_counts": dict(fc),
        },
        "questions": final,
    }
    Path("data/test_set/test_questions.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {len(final)} questions to data/test_set/test_questions.json")


if __name__ == "__main__":
    main()
