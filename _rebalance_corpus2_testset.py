"""Rebalance the corpus-2 test set: replace front-matter metadata-trivia questions
(issuing department, who approved, registration ID, target audience) with
SUBSTANTIVE policy-content questions from the SAME document + same category, with
the same deterministic quote verification. Keeps the 11/category balance and doc
coverage; only swaps the trivia items.
"""
import json
import re
from pathlib import Path

from _build_corpus2_testset import (
    DOCS, MINED, FINAL, gpt_json, find_verbatim, author_sys,
)

# front-matter markers in a QUESTION → flag as trivia to replace
TRIVIA_Q = re.compile(
    r"issuing department|who approved|which department issued|target audience|"
    r"under what identifier|registration|date of approval|\bapprover\b|repository|"
    r"document owner|version number", re.I)
# front-matter markers in a FACT quote → exclude from replacement authoring
TRIVIA_FACT = re.compile(
    r"issuing department|date of approval|target audience|\bapprover\b|repository|"
    r"mandatory|general use|public\b|policy owner|version|identifier gi-|gi-\d", re.I)

# map doc_name -> doc_id
NAME2ID = {v["doc_name"]: k for k, v in DOCS.items()}


def substantive_facts_blob(doc_id: str) -> str:
    mined = json.loads(MINED.read_text(encoding="utf-8"))
    facts = mined.get(doc_id, {}).get("facts", [])
    lines = []
    for f in facts:
        q = f.get("quote", "")
        if TRIVIA_FACT.search(q) or TRIVIA_FACT.search(f.get("fact", "")):
            continue  # skip front-matter facts
        lines.append(f'  [p{f["page_number"]}] "{q}"  ({f.get("kind","")}) — {f.get("fact","")}')
    return "\n".join(lines)


def main():
    data = json.loads(FINAL.read_text(encoding="utf-8"))
    questions = data["questions"]
    replaced, failed = [], []

    for i, q in enumerate(questions):
        if not TRIVIA_Q.search(q["question"]):
            continue
        cat = q["category"]
        # source doc: primary (single-doc) — for multi_hop/relational trivia we
        # re-anchor to the primary doc and author a same-category substantive Q.
        doc_name = q["source"]["doc_name"]
        doc_id = NAME2ID.get(doc_name)
        if not doc_id:
            failed.append((q["id"], "no doc_id")); continue
        blob = substantive_facts_blob(doc_id)
        if not blob.strip():
            failed.append((q["id"], "no substantive facts")); continue

        # author ONE substantive replacement in the same category, single-anchor
        sys = author_sys(cat if cat in ("local_fact", "definitional", "relational",
                                        "procedural_obligation", "negation_scope",
                                        "numeric_enumeration") else "local_fact", 3)
        user = (f"AVAILABLE VERIFIED FACTS (doc_id={doc_id}, page, exact quote) — all from "
                f"'{doc_name}':\n{blob}\n\nAuthor 3 SUBSTANTIVE '{cat}' questions about the "
                f"POLICY CONTENT (what the policy requires/states/defines) — NOT about document "
                f"front-matter (issuing department, approver, dates, IDs, target audience). "
                f"Each substring must be an exact quote from the facts above; use doc_id={doc_id}.")
        cands = gpt_json(sys, user)
        picked = None
        for c in cands:
            anchors = c.get("anchors") or [{"doc_id": c.get("doc_id") or doc_id,
                                            "page": c.get("page"), "substring": c.get("substring", "")}]
            a = anchors[0]
            v, p = find_verbatim(a.get("doc_id") or doc_id, a.get("page"), a.get("substring", ""))
            if v is not None and not TRIVIA_Q.search(c.get("question", "")):
                picked = {
                    "id": q["id"], "category": cat, "question": c["question"],
                    "expected_answer": c["expected_answer"],
                    "source": {"doc_name": doc_name, "page_number": p, "section": ""},
                    "verbatim_source_text": v, "difficulty": c.get("difficulty", "medium"),
                    "rationale": "rebalanced: substantive replacement for a front-matter-metadata question. " + c.get("rationale", ""),
                }
                break
        if picked:
            questions[i] = picked
            replaced.append((q["id"], q["question"][:45], picked["question"][:55]))
        else:
            failed.append((q["id"], "no verifiable substantive replacement"))

    data["questions"] = questions
    FINAL.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Replaced {len(replaced)} trivia questions:")
    for rid, old, new in replaced:
        print(f"  {rid}: [{old}...] -> [{new}...]")
    if failed:
        print(f"\nFailed to replace {len(failed)} (kept original):")
        for f in failed:
            print("  -", f)


if __name__ == "__main__":
    main()
