"""Scale the corpus-2 test set from 62 to ~100 verified questions: author NEW
questions per category (avoiding the existing ones), verify with the same
deterministic checks, and merge. Reuses _build_corpus2_testset.py helpers.
"""
import json
from collections import Counter, defaultdict

from _build_corpus2_testset import (
    DOCS, MINED, FINAL, gpt_json, find_verbatim, verify_absence, author_sys, facts_blob, TARGETS,
)

TARGET_PER_CAT = 11   # 9 x 11 = 99 (~100)
BUFFER = 4


def main():
    existing = json.loads(FINAL.read_text(encoding="utf-8"))["questions"]
    by_cat = defaultdict(list)
    for q in existing:
        by_cat[q["category"]].append(q)
    blob = facts_blob()

    new_verified = []
    for cat in TARGETS:
        have = len(by_cat[cat])
        need = TARGET_PER_CAT - have
        if need <= 0:
            print(f"  {cat}: have {have}, need 0 — skip")
            continue
        want = need + BUFFER
        existing_qs = "\n".join(f'- {q["question"]}' for q in by_cat[cat])
        print(f"  {cat}: have {have}, authoring {want} more")
        user = (f"AVAILABLE VERIFIED FACTS (doc_id, page, exact quote):\n{blob}\n\n"
                f"Author {want} NEW '{cat}' questions. DO NOT duplicate or paraphrase any of these existing questions:\n{existing_qs}\n")
        cands = gpt_json(author_sys(cat, want), user)
        kept = 0
        for c in cands:
            if kept >= need:
                break
            c["category"] = cat
            if cat == "unanswerable":
                ok, hits = verify_absence(c.get("absence_keywords", []))
                if not ok:
                    continue
                new_verified.append({
                    "category": cat, "question": c["question"], "expected_answer": c["expected_answer"],
                    "source": {"doc_name": "NONE", "page_number": 0, "section": ""},
                    "verbatim_source_text": "", "difficulty": c.get("difficulty", "medium"),
                    "rationale": c.get("rationale", ""),
                }); kept += 1
                continue
            anchors = c.get("anchors") or [{"doc_id": c.get("doc_id"), "page": c.get("page"), "substring": c.get("substring", "")}]
            verd, ok = [], True
            for a in anchors:
                v, p = find_verbatim(a.get("doc_id"), a.get("page"), a.get("substring", ""))
                if v is None:
                    ok = False; break
                verd.append((a["doc_id"], p, v))
            if not ok:
                continue
            entry = {
                "category": cat, "question": c["question"], "expected_answer": c["expected_answer"],
                "source": {"doc_name": DOCS[verd[0][0]]["doc_name"], "page_number": verd[0][1], "section": ""},
                "verbatim_source_text": verd[0][2], "difficulty": c.get("difficulty", "medium"),
                "rationale": c.get("rationale", ""),
            }
            if len(verd) > 1:
                entry["source_secondary"] = {"doc_name": DOCS[verd[1][0]]["doc_name"], "page_number": verd[1][1]}
                entry["verbatim_source_text_secondary"] = verd[1][2]
            new_verified.append(entry); kept += 1
        print(f"    added {kept}/{need}")

    merged = [{k: v for k, v in q.items() if k != "id"} for q in existing] + new_verified
    merged = [{"id": f"NQ-{i:03d}", **q} for i, q in enumerate(merged, 1)]
    FINAL.write_text(json.dumps({"questions": merged}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nTotal now {len(merged)} questions")
    print("categories:", dict(Counter(q["category"] for q in merged)))
    used = set(q["source"]["doc_name"] for q in merged if q["source"]["doc_name"] != "NONE")
    used |= set(q["source_secondary"]["doc_name"] for q in merged if "source_secondary" in q)
    print(f"docs covered: {len(used)}/11")


if __name__ == "__main__":
    main()
