"""Build a SECOND, fully-different verified corpus-2 (Nestlé) test set (v2).

Same rigor + schema + 9-category taxonomy as test_questions_corpus2.json, but
every question must be NEW: fresh fact-mining pass (excluding quotes already
used), authoring prompts carry the existing questions as a do-not-duplicate
list, and a deterministic dedup gate rejects any candidate too similar to the
existing set (token-Jaccard >= 0.55 on question text, or same anchor quote in
the same category).

Run on gpt-5.1 (deployment "gpt-4o") — label eval results accordingly.

Stages:
    python _build_corpus2_v2.py --stage mine     # fresh facts -> _mined_facts_corpus2_v2.json
    python _build_corpus2_v2.py --stage author   # -> _authored_corpus2_v2.json
    python _build_corpus2_v2.py --stage verify   # deterministic -> test_questions_corpus2_v2.json
    python _build_corpus2_v2.py --stage all
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from _build_corpus2_testset import (
    DOCS, CAT_GUIDE, author_sys, canon, doc_text_with_pages, find_verbatim,
    gpt_json, verify_absence,
)

MINED_V2 = Path("data/test_set/_mined_facts_corpus2_v2.json")
AUTHORED_V2 = Path("data/test_set/_authored_corpus2_v2.json")
FINAL_V2 = Path("data/test_set/test_questions_corpus2_v2.json")

# existing sets to exclude (rebalanced current + pre-rebalance backup)
EXISTING_FILES = [
    Path("data/test_set/test_questions_corpus2.json"),
    Path("data/test_set/test_questions_corpus2.pretrivia.json"),
]

# 12 local_fact + 11 x 8 others = 100
TARGETS = {
    "local_fact": 12, "definitional": 11, "relational": 11,
    "procedural_obligation": 11, "negation_scope": 11, "numeric_enumeration": 11,
    "multi_hop_synthesis": 11, "cross_doc_disambiguation": 11, "unanswerable": 11,
}
BUFFER = 5  # author extra per category to survive rejections + dedup

_STOP = {"the", "a", "an", "of", "in", "on", "to", "for", "and", "or", "is",
         "are", "what", "which", "who", "how", "does", "do", "did", "nestle",
         "nestlé", "policy", "document", "according", "under", "by", "at", "it"}


def _tokens(q: str) -> set:
    return {t for t in re.findall(r"[a-z0-9]+", canon(q)) if t not in _STOP and len(t) > 2}


def load_existing():
    """All previously-used questions + their anchor quotes (canon)."""
    questions, anchors = [], set()
    for f in EXISTING_FILES:
        if not f.exists():
            continue
        for q in json.loads(f.read_text(encoding="utf-8"))["questions"]:
            questions.append(q)
            for key in ("verbatim_source_text", "verbatim_source_text_secondary"):
                v = q.get(key)
                if v:
                    anchors.add(canon(v))
    return questions, anchors


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# ---------------------------------------------------------------------------
# Stage A — fresh mine (exclude already-mined quotes)
# ---------------------------------------------------------------------------
MINE_V2_SYS = """You extract VERIFIABLE FACTS from a corporate policy document for building a QA test set.
Return ONLY a JSON array. Each object:
{"page_number": <int>, "quote": "<a SHORT exact verbatim phrase copied character-for-character from the text, one sentence or clause, under 180 chars>", "fact": "<the fact in your own words>", "kind": "local_fact|definition|obligation|number|relation"}
Rules:
- The "quote" MUST be copied EXACTLY as it appears in the provided text (same words, same order) so it can be found by substring match. Do not paraphrase the quote.
- Prefer concrete, checkable facts: applicability scopes, definitions, numeric thresholds, obligations ("must"/"shall"), named responsible parties, prohibitions, exceptions.
- CRITICAL: a list of ALREADY-USED quotes follows the document. Do NOT return any fact whose quote overlaps or restates one of those — find DIFFERENT facts from OTHER sentences/pages.
- Avoid document front-matter trivia (issuing department, approval dates, version numbers, target audience).
- 20-30 facts spread across the document's pages."""


def stage_mine():
    old_mined = Path("data/test_set/_mined_facts_corpus2.json")
    old = json.loads(old_mined.read_text(encoding="utf-8")) if old_mined.exists() else {}
    all_facts = {}
    for doc_id, meta in DOCS.items():
        used = [f["quote"] for f in old.get(doc_id, {}).get("facts", [])]
        used_blob = "\n".join(f'- "{u}"' for u in used) or "(none)"
        print(f"  mining {doc_id}: {meta['doc_name'][:55]} (excluding {len(used)} used quotes)")
        text = doc_text_with_pages(meta["path"])
        facts = gpt_json(MINE_V2_SYS,
                         f"DOCUMENT: {meta['doc_name']}\n\n{text}\n\nALREADY-USED QUOTES (do not reuse):\n{used_blob}")
        used_canon = {canon(u) for u in used}
        good = []
        for f in facts:
            q = f.get("quote", "")
            if canon(q) in used_canon:
                continue
            v, p = find_verbatim(doc_id, f.get("page_number"), q)
            if v is not None:
                f["page_number"] = p
                f["verified_item"] = v
                good.append(f)
        print(f"    {len(good)}/{len(facts)} fresh facts verified")
        all_facts[doc_id] = {"doc_name": meta["doc_name"], "facts": good}
    MINED_V2.write_text(json.dumps(all_facts, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(len(v["facts"]) for v in all_facts.values())
    print(f"\nWrote {total} fresh verified facts -> {MINED_V2}")


# ---------------------------------------------------------------------------
# Stage B — author (with do-not-duplicate list)
# ---------------------------------------------------------------------------
def facts_blob_v2():
    mined = json.loads(MINED_V2.read_text(encoding="utf-8"))
    lines = []
    for doc_id, v in mined.items():
        lines.append(f"\n=== {doc_id}: {v['doc_name']} ===")
        for f in v["facts"]:
            lines.append(f"  [p{f['page_number']}] \"{f['quote']}\"  ({f.get('kind','')}) — {f.get('fact','')}")
    return "\n".join(lines)


def stage_author():
    existing, _ = load_existing()
    by_cat = defaultdict(list)
    for q in existing:
        by_cat[q["category"]].append(q["question"])
    blob = facts_blob_v2()
    out = []
    for cat, n in TARGETS.items():
        want = n + BUFFER
        avoid = "\n".join(f"- {t}" for t in by_cat.get(cat, [])) or "(none)"
        print(f"  authoring {cat}: {want} (avoiding {len(by_cat.get(cat, []))} existing)")
        user = (f"AVAILABLE VERIFIED FACTS (doc_id, page, exact quote):\n{blob}\n\n"
                f"EXISTING '{cat}' QUESTIONS — your new questions must ask about DIFFERENT facts "
                f"and must NOT be rephrasings of any of these:\n{avoid}\n\n"
                f"Author {want} NEW '{cat}' questions.")
        cands = gpt_json(author_sys(cat, want), user)
        for c in cands:
            c["category"] = cat
        out.extend(cands)
    AUTHORED_V2.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {len(out)} candidates -> {AUTHORED_V2}")


# ---------------------------------------------------------------------------
# Stage C — verify + dedup + assemble
# ---------------------------------------------------------------------------
def stage_verify():
    existing, used_anchors = load_existing()
    existing_toks = [(_tokens(q["question"]), q["id"]) for q in existing]
    cands = json.loads(AUTHORED_V2.read_text(encoding="utf-8"))
    verified, rejected = defaultdict(list), []
    seen_new_toks = []  # dedup within the new set too

    def too_similar(qtext):
        t = _tokens(qtext)
        for et, eid in existing_toks:
            if jaccard(t, et) >= 0.55:
                return f"dup-of-existing {eid}"
        for nt, nid in seen_new_toks:
            if jaccard(t, nt) >= 0.65:
                return f"dup-of-new {nid}"
        return None

    for c in cands:
        cat = c.get("category")
        qtext = c.get("question", "")
        dup = too_similar(qtext)
        if dup:
            rejected.append((cat, qtext[:60], dup))
            continue

        if cat == "unanswerable":
            ok, hits = verify_absence(c.get("absence_keywords", []))
            if not ok:
                rejected.append((cat, qtext[:60], f"keyword(s) present: {hits}"))
                continue
            entry = {
                "category": cat, "question": qtext, "expected_answer": c["expected_answer"],
                "source": {"doc_name": "NONE", "page_number": 0, "section": ""},
                "verbatim_source_text": "", "difficulty": c.get("difficulty", "medium"),
                "rationale": c.get("rationale", ""),
            }
            verified[cat].append(entry)
            seen_new_toks.append((_tokens(qtext), qtext[:30]))
            continue

        anchors = c.get("anchors")
        if not anchors:
            anchors = [{"doc_id": c.get("doc_id"), "page": c.get("page"), "substring": c.get("substring", "")}]
        verd, ok = [], True
        for a in anchors:
            v, p = find_verbatim(a.get("doc_id"), a.get("page"), a.get("substring", ""))
            if v is None:
                ok = False
                rejected.append((cat, qtext[:60], f"anchor not found: {a.get('doc_id')} p{a.get('page')} '{str(a.get('substring'))[:40]}'"))
                break
            if canon(v) in used_anchors and cat != "cross_doc_disambiguation":
                ok = False
                rejected.append((cat, qtext[:60], "anchor quote already used in v1 set"))
                break
            verd.append((a["doc_id"], p, v))
        if not ok:
            continue
        first = verd[0]
        entry = {
            "category": cat, "question": qtext, "expected_answer": c["expected_answer"],
            "source": {"doc_name": DOCS[first[0]]["doc_name"], "page_number": first[1], "section": ""},
            "verbatim_source_text": first[2], "difficulty": c.get("difficulty", "medium"),
            "rationale": c.get("rationale", ""),
        }
        if len(verd) > 1:
            entry["source_secondary"] = {"doc_name": DOCS[verd[1][0]]["doc_name"], "page_number": verd[1][1]}
            entry["verbatim_source_text_secondary"] = verd[1][2]
        verified[cat].append(entry)
        seen_new_toks.append((_tokens(qtext), qtext[:30]))

    final = []
    for cat, target in TARGETS.items():
        kept = verified[cat][:target]
        final.extend(kept)
        print(f"  {cat}: {len(verified[cat])} verified, kept {len(kept)}/{target}")
    for i, q in enumerate(final, 1):
        q["id"] = f"NV2-{i:03d}"
    final = [{"id": q.pop("id"), **q} for q in final]

    FINAL_V2.write_text(json.dumps({"questions": final}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {len(final)} verified questions -> {FINAL_V2}")
    print(f"Rejected {len(rejected)}:")
    for r in rejected[:30]:
        print("  -", r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["mine", "author", "verify", "all"], default="all")
    args = ap.parse_args()
    if args.stage in ("mine", "all"):
        print("=== STAGE A: fresh mine ===");   stage_mine()
    if args.stage in ("author", "all"):
        print("\n=== STAGE B: author (no-dup) ==="); stage_author()
    if args.stage in ("verify", "all"):
        print("\n=== STAGE C: verify + dedup + assemble ==="); stage_verify()


if __name__ == "__main__":
    main()
