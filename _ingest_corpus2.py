"""Corpus-2 (Nestlé) ingestion orchestrator — fully isolated from corpus 1.

Isolation design (nothing corpus-1 is touched):
  - Normal RAG  -> NEW Qdrant collection  'nestle_corpus2'   (via QDRANT_COLLECTION env)
  - Graph RAG   -> NEW Neo4j database      'corpus2'          (via NEO4J_DATABASE env)
  - PageIndex   -> NEW tree dir            'data/pageindex_corpus2/'  (TreeBuilder output_dir)

Why env vars for Normal+Graph: VectorStore() reads QDRANT_COLLECTION and GraphStore()
reads NEO4J_DATABASE, and load_dotenv(override=False) means a value already set in the
environment wins over .env. So we set them here and run the existing ingest.py /
ingest_graph.py unchanged as subprocesses — zero risk to the corpus-1 code paths.

Dependency order (per ingest_graph.py): Normal RAG must run first for every doc, because
Graph RAG pulls each doc's chunks FROM the corpus-2 Qdrant collection (it does not
re-chunk). So: all Normal, then all Graph, then PageIndex.

Usage:
    python _ingest_corpus2.py --preflight        # just check connectivity + list docs
    python _ingest_corpus2.py --stage normal      # Qdrant only
    python _ingest_corpus2.py --stage graph       # Neo4j only (needs normal done first)
    python _ingest_corpus2.py --stage pageindex   # trees only
    python _ingest_corpus2.py --stage all         # everything, in order
    python _ingest_corpus2.py --stage all --limit 2   # smoke test on first 2 docs
"""
import argparse
import glob
import os
import subprocess
import sys
from pathlib import Path

# ---- Corpus-2 config (the ONLY place these names live) ----
COLLECTION = "nestle_corpus2"
DATABASE = "corpus2"
TREE_DIR = "data/pageindex_corpus2"
DOC_ROOT = "data/document2"
PY = sys.executable  # abs path to the venv python running this script (robust for subprocess)

CORPUS_ENV = {"QDRANT_COLLECTION": COLLECTION, "NEO4J_DATABASE": DATABASE}


def discover_docs():
    """Return sorted [(json_path, pdf_path)] for every Doc__* folder."""
    out = []
    for d in sorted(glob.glob(f"{DOC_ROOT}/Doc__*"),
                    key=lambda p: int(Path(p).name.split("__")[1])):
        js = sorted(glob.glob(f"{d}/*.json"))
        pdf = sorted(glob.glob(f"{d}/*.pdf"))
        if js and pdf:
            out.append((Path(js[0]), Path(pdf[0])))
        else:
            print(f"  WARN: {d} missing json or pdf — skipped")
    return out


def run(cmd, label):
    env = {**os.environ, **CORPUS_ENV}
    print(f"\n>>> {label}\n    {' '.join(str(c) for c in cmd)}")
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        print(f"    FAILED (exit {r.returncode}) — stopping.")
        sys.exit(1)


def preflight(docs):
    print(f"Corpus 2 config: collection={COLLECTION!r}  db={DATABASE!r}  trees={TREE_DIR!r}")
    print(f"Docs discovered: {len(docs)}")
    for js, pdf in docs:
        print(f"  - {js.stem}")
    # Qdrant reachability
    try:
        import os as _os
        from dotenv import load_dotenv; load_dotenv()
        from qdrant_client import QdrantClient
        c = QdrantClient(url=_os.getenv("QDRANT_URL"), api_key=_os.getenv("QDRANT_API_KEY"), timeout=15)
        cols = [x.name for x in c.get_collections().collections]
        print(f"\nQdrant OK. Existing collections: {cols}")
        print(f"  '{COLLECTION}' exists: {COLLECTION in cols} (will be created on first ingest)")
    except Exception as e:
        print(f"\nQdrant ERROR: {e}")
    # Neo4j corpus2 reachability
    try:
        env = {**os.environ, **CORPUS_ENV}
        check = subprocess.run(
            [PY, "-c",
             "import os;from dotenv import load_dotenv;load_dotenv();"
             "from neo4j import GraphDatabase;"
             "d=GraphDatabase.driver(os.getenv('NEO4J_URI'),auth=(os.getenv('NEO4J_USERNAME'),os.getenv('NEO4J_PASSWORD')));"
             "s=d.session(database=os.getenv('NEO4J_DATABASE'));"
             "print('Neo4j db', os.getenv('NEO4J_DATABASE'), 'reachable; node count =', s.run('MATCH (n) RETURN count(n) AS c').single()['c']);"
             "s.close();d.close()"],
            env=env, capture_output=True, text=True)
        print((check.stdout or check.stderr).strip())
    except Exception as e:
        print(f"Neo4j ERROR: {e}")


def stage_normal(docs):
    print(f"\n{'='*60}\nSTAGE 1 — Normal RAG (Qdrant collection {COLLECTION!r})\n{'='*60}")
    for i, (js, pdf) in enumerate(docs):
        cmd = [PY, "ingest.py", "--input", str(js), "--strategy", "hierarchical"]
        if i == 0:
            cmd.append("--recreate")  # fresh collection on first doc
        run(cmd, f"[{i+1}/{len(docs)}] Normal: {js.stem}")


def stage_graph(docs):
    print(f"\n{'='*60}\nSTAGE 2 — Graph RAG (Neo4j db {DATABASE!r})\n{'='*60}")
    for i, (js, pdf) in enumerate(docs):
        ctx = f"Nestlé corporate governance/compliance policy document titled '{js.stem}'"
        cmd = [PY, "ingest_graph.py", "--input", str(js), "--doc-context", ctx, "--yes"]
        run(cmd, f"[{i+1}/{len(docs)}] Graph: {js.stem}")


def stage_pageindex(docs):
    print(f"\n{'='*60}\nSTAGE 3 — PageIndex trees ({TREE_DIR})\n{'='*60}")
    from src.pageindex_rag.tree_builder import TreeBuilder
    builder = TreeBuilder(output_dir=TREE_DIR)
    failures = []
    for i, (js, pdf) in enumerate(docs):
        print(f"\n[{i+1}/{len(docs)}] Tree: {pdf.name}")
        try:
            builder.build(str(pdf))  # cached trees load instantly; only new ones build
        except Exception as e:
            print(f"  FAILED to build tree for {pdf.name!r}: {type(e).__name__}: {str(e)[:200]}")
            failures.append(pdf.name)
    if failures:
        print(f"\n  {len(failures)} tree(s) failed: {failures}")
    else:
        print("\n  All trees built successfully.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["normal", "graph", "pageindex", "all"], default="all")
    ap.add_argument("--limit", type=int, default=None, help="first N docs only (smoke test)")
    ap.add_argument("--preflight", action="store_true", help="only check connectivity + list docs")
    args = ap.parse_args()

    docs = discover_docs()
    if args.limit:
        docs = docs[:args.limit]

    if args.preflight:
        preflight(docs)
        return

    if args.stage in ("normal", "all"):
        stage_normal(docs)
    if args.stage in ("graph", "all"):
        stage_graph(docs)
    if args.stage in ("pageindex", "all"):
        stage_pageindex(docs)

    print(f"\n{'='*60}\nCorpus-2 ingestion ({args.stage}) complete for {len(docs)} docs.\n{'='*60}")


if __name__ == "__main__":
    main()
