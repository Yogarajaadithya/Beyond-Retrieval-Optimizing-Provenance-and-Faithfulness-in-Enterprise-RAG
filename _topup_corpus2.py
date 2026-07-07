"""Top-up: author + verify a few questions for the 3 corpus-2 docs missing from
test_questions_corpus2.json (D8 Environmental Sustainability, D10 Quality Policy,
D11 Supplier Code Appendix), so the test set covers all 11 docs. Reuses the mined
facts + the same deterministic verification as _build_corpus2_testset.py.
"""
import json
from pathlib import Path

from _build_corpus2_testset import DOCS, MINED, FINAL, gpt_json, find_verbatim

MISSING = ["D8", "D10", "D11"]
PER_DOC = 4  # author this many per missing doc (verify trims failures)

SYS = """You author VERIFIED questions for a corporate-policy QA test set, anchored to ONE Nestlé document.
Return ONLY a JSON array. Each object:
{"category":"<local_fact|definitional|procedural_obligation|numeric_enumeration|negation_scope>","question":"...","expected_answer":"...","page":<int>,"substring":"<an EXACT verbatim phrase copied from the provided facts>","difficulty":"easy|medium|hard","rationale":"..."}
Rules:
- Every 'substring' MUST be copied exactly from one of the provided verbatim quotes (so it verifies by substring match).
- Prefer medium difficulty where possible. Self-contained questions. Vary the category."""


def main():
    mined = json.loads(MINED.read_text(encoding="utf-8"))
    final = json.loads(FINAL.read_text(encoding="utf-8"))["questions"]

    new_entries = []
    for doc_id in MISSING:
        meta = mined[doc_id]
        facts = "\n".join(f'  [p{f["page_number"]}] "{f["quote"]}"  ({f.get("kind","")}) — {f.get("fact","")}'
                          for f in meta["facts"])
        print(f"authoring {doc_id}: {meta['doc_name'][:50]}")
        cands = gpt_json(SYS, f"DOCUMENT {doc_id}: {meta['doc_name']}\nVERIFIED FACTS:\n{facts}\n\nAuthor {PER_DOC} questions anchored to THIS document.")
        kept = 0
        for c in cands:
            v, p = find_verbatim(doc_id, c.get("page"), c.get("substring", ""))
            if v is None:
                continue
            new_entries.append({
                "category": c["category"], "question": c["question"],
                "expected_answer": c["expected_answer"],
                "source": {"doc_name": DOCS[doc_id]["doc_name"], "page_number": p, "section": ""},
                "verbatim_source_text": v, "difficulty": c.get("difficulty", "medium"),
                "rationale": c.get("rationale", ""),
            })
            kept += 1
        print(f"  verified {kept}/{len(cands)}")

    merged = final + new_entries
    for i, q in enumerate(merged, 1):
        q.pop("id", None)
    merged = [{"id": f"NQ-{i:03d}", **q} for i, q in enumerate(merged, 1)]
    FINAL.write_text(json.dumps({"questions": merged}, indent=2, ensure_ascii=False), encoding="utf-8")

    from collections import Counter
    used = set(q["source"]["doc_name"] for q in merged if q["source"]["doc_name"] != "NONE")
    used |= set(q["source_secondary"]["doc_name"] for q in merged if "source_secondary" in q)
    print(f"\nAdded {len(new_entries)}; total now {len(merged)}; docs covered {len(used)}/11")
    print("categories:", dict(Counter(q["category"] for q in merged)))


if __name__ == "__main__":
    main()
