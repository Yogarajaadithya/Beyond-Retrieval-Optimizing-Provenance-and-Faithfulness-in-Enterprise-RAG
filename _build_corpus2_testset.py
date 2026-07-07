"""Build a VERIFIED corpus-2 (Nestlé) test set — same rigor + schema as corpus 1 v2.

GPT does the heavy lifting (fact mining + question authoring); verification is
DETERMINISTIC (no GPT) — every answerable question's verbatim quote must be an
exact substring of its named source doc, and every unanswerable must have all
its absence-keywords genuinely absent from the whole corpus. Rejections are
logged, not silently dropped.

Matches test_questions_v2.json: same 9 categories, same fields
(id/category/question/expected_answer/source/verbatim_source_text/difficulty/rationale).

Stages:
    python _build_corpus2_testset.py --stage mine     # 11 GPT calls -> _mined_facts_corpus2.json
    python _build_corpus2_testset.py --stage author   # ~9 GPT calls -> _authored_corpus2.json
    python _build_corpus2_testset.py --stage verify   # deterministic -> test_questions_corpus2.json
    python _build_corpus2_testset.py --stage all
"""
import argparse
import glob
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()

DOC_ROOT = "data/document2"
MINED = Path("data/test_set/_mined_facts_corpus2.json")
AUTHORED = Path("data/test_set/_authored_corpus2.json")
FINAL = Path("data/test_set/test_questions_corpus2.json")

# ~50 target with buffer authored (verify trims failures)
TARGETS = {
    "local_fact": 6, "definitional": 6, "relational": 6, "procedural_obligation": 6,
    "negation_scope": 5, "numeric_enumeration": 5, "multi_hop_synthesis": 6,
    "cross_doc_disambiguation": 5, "unanswerable": 5,
}
BUFFER = 3  # author this many extra per category to survive rejections

llm = AzureOpenAI(api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                   api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                   azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
                   timeout=120, max_retries=2)
DEP = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")


# ---------------------------------------------------------------------------
# Doc loading + verification (mirrors _assemble_test_set.py exactly)
# ---------------------------------------------------------------------------
def canon(x: str) -> str:
    x = re.sub(r"\s+", " ", x or "")
    return (x.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
             .replace("–", "-").replace("—", "-").strip().lower())


def discover_docs():
    """Return {doc_id: {"path", "doc_name"}} keyed D1..D11 (stable IDs for GPT)."""
    docs = {}
    for d in sorted(glob.glob(f"{DOC_ROOT}/Doc__*"),
                    key=lambda p: int(Path(p).name.split("__")[1])):
        js = sorted(glob.glob(f"{d}/*.json"))
        if not js:
            continue
        n = int(Path(d).name.split("__")[1])
        docs[f"D{n}"] = {"path": js[0], "doc_name": Path(js[0]).stem}
    return docs


DOCS = discover_docs()
_doc_cache = {}


def load_doc(path):
    if path not in _doc_cache:
        _doc_cache[path] = json.load(open(path, encoding="utf-8"))
    return _doc_cache[path]


def doc_text_with_pages(path, max_chars=48000):
    """Full doc text with [Page N] markers, one item per line (so GPT quotes within an item)."""
    d = load_doc(path)
    out, total = [], 0
    for pg in d["pages"]:
        line = f"\n[Page {pg.get('page_number')}]"
        out.append(line); total += len(line)
        for it in pg.get("items", []):
            v = (it.get("value") or it.get("md") or "").strip()
            if v:
                out.append(v); total += len(v)
                if total > max_chars:
                    return "\n".join(out) + "\n[...truncated...]"
    return "\n".join(out)


def find_verbatim(doc_id, page, substring):
    """(full_item_text, actual_page) or (None, None). Same logic as corpus-1 assembler."""
    if doc_id not in DOCS:
        return None, None
    d = load_doc(DOCS[doc_id]["path"])
    target = canon(substring)
    if not target:
        return None, None
    for pg in d["pages"]:                       # stated page first
        if pg.get("page_number") == page:
            for it in pg.get("items", []):
                v = it.get("value") or it.get("md") or ""
                if target in canon(v):
                    return re.sub(r"\s+", " ", v).strip(), page
    for pg in d["pages"]:                        # anywhere
        for it in pg.get("items", []):
            v = it.get("value") or it.get("md") or ""
            if target in canon(v):
                return re.sub(r"\s+", " ", v).strip(), pg.get("page_number")
    return None, None


_corpus = None
def corpus_text():
    global _corpus
    if _corpus is None:
        chunks = []
        for meta in DOCS.values():
            d = load_doc(meta["path"])
            for pg in d["pages"]:
                for it in pg.get("items", []):
                    v = it.get("value") or it.get("md") or ""
                    if v.strip():
                        chunks.append(v)
        _corpus = canon(" ".join(chunks))
    return _corpus


def verify_absence(keywords):
    c = corpus_text()
    hits = [kw for kw in keywords if canon(kw) in c]
    return (len(hits) == 0), hits


def gpt_json(system, user, retries=3):
    """Call GPT, parse a JSON array/object from the reply."""
    for attempt in range(retries):
        try:
            r = llm.chat.completions.create(
                model=DEP, temperature=0.4,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}])
            raw = r.choices[0].message.content.strip()
            s, e = raw.find("["), raw.rfind("]")
            if s < 0:
                s, e = raw.find("{"), raw.rfind("}")
            return json.loads(raw[s:e + 1])
        except Exception as ex:
            print(f"    parse/api retry {attempt+1}: {str(ex)[:100]}")
            time.sleep(2)
    return []


# ---------------------------------------------------------------------------
# Stage A — mine facts
# ---------------------------------------------------------------------------
MINE_SYS = """You extract VERIFIABLE FACTS from a corporate policy document for building a QA test set.
Return ONLY a JSON array. Each object:
{"page_number": <int>, "quote": "<a SHORT exact verbatim phrase copied character-for-character from the text, one sentence or clause, under 180 chars>", "fact": "<the fact in your own words>", "kind": "local_fact|definition|obligation|number|relation"}
Rules:
- The "quote" MUST be copied EXACTLY as it appears in the provided text (same words, same order) so it can be found by substring match. Do not paraphrase the quote.
- Prefer concrete, checkable facts: applicability scopes, definitions, numeric thresholds, obligations ("must"/"shall"), named responsible parties, prohibitions.
- 15-25 facts spread across the document's pages."""


def stage_mine():
    all_facts = {}
    for doc_id, meta in DOCS.items():
        print(f"  mining {doc_id}: {meta['doc_name'][:55]}")
        text = doc_text_with_pages(meta["path"])
        facts = gpt_json(MINE_SYS, f"DOCUMENT: {meta['doc_name']}\n\n{text}")
        # keep only facts whose quote actually verifies (quality gate at mine time)
        good = []
        for f in facts:
            v, p = find_verbatim(doc_id, f.get("page_number"), f.get("quote", ""))
            if v is not None:
                f["page_number"] = p
                f["verified_item"] = v
                good.append(f)
        print(f"    {len(good)}/{len(facts)} facts verified")
        all_facts[doc_id] = {"doc_name": meta["doc_name"], "facts": good}
    MINED.write_text(json.dumps(all_facts, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(len(v["facts"]) for v in all_facts.values())
    print(f"\nWrote {total} verified facts across {len(all_facts)} docs -> {MINED}")


# ---------------------------------------------------------------------------
# Stage B — author questions (per category)
# ---------------------------------------------------------------------------
CAT_GUIDE = {
    "local_fact": "A single fact answerable from ONE place in ONE doc (scope, a named party, a definition value).",
    "definitional": "Asks what a term/policy means; answer is a definition stated in one doc.",
    "relational": "Relates two entities within the corpus (who approves/oversees/reports-to what).",
    "procedural_obligation": "A 'must/shall' obligation or required procedure ('what must a supplier do…').",
    "negation_scope": "Tests a limit/exception/prohibition ('what is NOT permitted', 'except…').",
    "numeric_enumeration": "Answer is a number, list, or set of items stated in the doc.",
    "multi_hop_synthesis": "Requires combining TWO facts (often two pages/sections) to answer.",
    "cross_doc_disambiguation": "Requires facts from TWO DIFFERENT documents to answer correctly.",
    "unanswerable": "Plausibly about a covered topic BUT the specific fact is genuinely absent from the whole corpus.",
}


def author_sys(cat, n):
    common = """Return ONLY a JSON array of question objects. Author for a corporate-policy QA test set on the Nestlé corpus.
Difficulty ∈ easy|medium|hard. Every 'question' must be self-contained and answerable (or, for unanswerable, genuinely not answerable) from the corpus.
"""
    if cat == "unanswerable":
        schema = """Each object:
{"category":"unanswerable","question":"...","expected_answer":"Not answerable from the corpus. <one sentence why>","absence_keywords":["<3-6 distinctive phrases that would appear IF the answer were present>"],"difficulty":"...","rationale":"..."}
The question must sound plausibly answerable (about a topic the corpus discusses) but the SPECIFIC fact must be absent. absence_keywords are exact phrases we will confirm do NOT appear in the corpus."""
    elif cat in ("multi_hop_synthesis", "cross_doc_disambiguation"):
        schema = """Each object:
{"category":"%s","question":"...","expected_answer":"...","anchors":[{"doc_id":"D#","page":<int>,"substring":"<exact verbatim phrase from that doc/page>"},{"doc_id":"D#","page":<int>,"substring":"<exact verbatim phrase>"}],"difficulty":"...","rationale":"..."}
Use TWO anchors from %s. Each substring MUST be copied exactly from the provided facts.""" % (
            cat, "TWO DIFFERENT documents" if cat == "cross_doc_disambiguation" else "the same or different docs (two supporting facts)")
    else:
        schema = """Each object:
{"category":"%s","question":"...","expected_answer":"...","doc_id":"D#","page":<int>,"substring":"<exact verbatim phrase copied from the facts>","difficulty":"...","rationale":"..."}
The substring MUST be one of the provided verbatim quotes (or an exact sub-phrase of one).""" % cat
    return common + f"\nCategory = {cat}: {CAT_GUIDE[cat]}\nAuthor exactly {n} questions.\n" + schema


def facts_blob(cross_doc=False):
    mined = json.loads(MINED.read_text(encoding="utf-8"))
    lines = []
    for doc_id, v in mined.items():
        lines.append(f"\n=== {doc_id}: {v['doc_name']} ===")
        for f in v["facts"]:
            lines.append(f"  [p{f['page_number']}] \"{f['quote']}\"  ({f.get('kind','')}) — {f.get('fact','')}")
    return "\n".join(lines)


def stage_author():
    blob = facts_blob()
    out = []
    for cat, n in TARGETS.items():
        want = n + BUFFER
        print(f"  authoring {cat}: {want}")
        cands = gpt_json(author_sys(cat, want),
                         f"AVAILABLE VERIFIED FACTS (doc_id, page, exact quote):\n{blob}\n\nAuthor {want} '{cat}' questions.")
        for c in cands:
            c["category"] = cat
        out.extend(cands)
    AUTHORED.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {len(out)} candidates -> {AUTHORED}")


# ---------------------------------------------------------------------------
# Stage C — verify + assemble
# ---------------------------------------------------------------------------
def stage_verify():
    cands = json.loads(AUTHORED.read_text(encoding="utf-8"))
    verified, rejected = defaultdict(list), []

    for c in cands:
        cat = c.get("category")
        if cat == "unanswerable":
            ok, hits = verify_absence(c.get("absence_keywords", []))
            if not ok:
                rejected.append((cat, c.get("question", "")[:60], f"keyword(s) present: {hits}"))
                continue
            verified[cat].append({
                "category": cat, "question": c["question"], "expected_answer": c["expected_answer"],
                "source": {"doc_name": "NONE", "page_number": 0, "section": ""},
                "verbatim_source_text": "", "difficulty": c.get("difficulty", "medium"),
                "rationale": c.get("rationale", ""),
            })
            continue

        anchors = c.get("anchors")
        if not anchors:  # single-anchor
            anchors = [{"doc_id": c.get("doc_id"), "page": c.get("page"), "substring": c.get("substring", "")}]
        verd = []
        ok = True
        for a in anchors:
            v, p = find_verbatim(a.get("doc_id"), a.get("page"), a.get("substring", ""))
            if v is None:
                ok = False
                rejected.append((cat, c.get("question", "")[:60], f"anchor not found: {a.get('doc_id')} p{a.get('page')} '{str(a.get('substring'))[:40]}'"))
                break
            verd.append((a["doc_id"], p, v))
        if not ok:
            continue
        first = verd[0]
        entry = {
            "category": cat, "question": c["question"], "expected_answer": c["expected_answer"],
            "source": {"doc_name": DOCS[first[0]]["doc_name"], "page_number": first[1], "section": ""},
            "verbatim_source_text": first[2], "difficulty": c.get("difficulty", "medium"),
            "rationale": c.get("rationale", ""),
        }
        if len(verd) > 1:
            entry["source_secondary"] = {"doc_name": DOCS[verd[1][0]]["doc_name"], "page_number": verd[1][1]}
            entry["verbatim_source_text_secondary"] = verd[1][2]
        verified[cat].append(entry)

    # trim to targets, assign ids
    final = []
    for cat, target in TARGETS.items():
        kept = verified[cat][:target]
        final.extend(kept)
        print(f"  {cat}: {len(verified[cat])} verified, kept {len(kept)}/{target}")
    for i, q in enumerate(final, 1):
        q["id"] = f"NQ-{i:03d}"
    final = [{"id": q.pop("id"), **q} for q in final]

    FINAL.write_text(json.dumps({"questions": final}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {len(final)} verified questions -> {FINAL}")
    print(f"Rejected {len(rejected)}:")
    for r in rejected[:25]:
        print("  -", r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["mine", "author", "verify", "all"], default="all")
    args = ap.parse_args()
    if args.stage in ("mine", "all"):
        print("=== STAGE A: mine facts ===");   stage_mine()
    if args.stage in ("author", "all"):
        print("\n=== STAGE B: author questions ==="); stage_author()
    if args.stage in ("verify", "all"):
        print("\n=== STAGE C: verify + assemble ==="); stage_verify()


if __name__ == "__main__":
    main()
