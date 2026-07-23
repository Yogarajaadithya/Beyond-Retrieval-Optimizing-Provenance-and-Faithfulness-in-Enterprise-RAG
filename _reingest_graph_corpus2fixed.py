"""Graph re-ingest for corpus 2 on the FIXED chunks -> NEW Neo4j db 'corpus2fixed'.

The published `corpus2` Neo4j DB and `nestle_corpus2` Qdrant collection are left
untouched. This drives ingest_graph.py per doc with env pointed at the fixed
stores (chunks are pulled from Qdrant `nestle_corpus2_fixed`, entities written to
Neo4j `corpus2fixed`). Resilient: continues on per-doc failure, prints a summary.

Prereqs: `nestle_corpus2_fixed` Qdrant collection populated (417 chunks) and the
`corpus2fixed` Neo4j database created + online.

    python _reingest_graph_corpus2fixed.py
"""
import glob
import os
import subprocess
import sys
from pathlib import Path

DOC_ROOT = "data/document2"
ENV = dict(os.environ,
           QDRANT_COLLECTION="nestle_corpus2_fixed",
           NEO4J_DATABASE="corpus2fixed")


def docs():
    out = []
    for d in sorted(glob.glob(f"{DOC_ROOT}/Doc__*"),
                    key=lambda p: int(Path(p).name.split("__")[1])):
        js = sorted(glob.glob(f"{d}/*.json"))
        if js:
            out.append(Path(js[0]))
    return out


def main():
    ds = docs()
    print(f"Graph re-ingest: {len(ds)} docs -> Neo4j 'corpus2fixed' (chunks from 'nestle_corpus2_fixed')")
    failed = []
    for i, js in enumerate(ds, 1):
        ctx = f"Nestlé corporate governance/compliance policy document titled '{js.stem}'"
        cmd = [sys.executable, "ingest_graph.py", "--input", str(js), "--doc-context", ctx, "--yes"]
        print(f"\n{'='*70}\n[{i}/{len(ds)}] {js.stem}\n{'='*70}")
        r = subprocess.run(cmd, env=ENV)
        if r.returncode != 0:
            print(f"  !! FAILED (exit {r.returncode}) — continuing")
            failed.append(js.stem)
    print(f"\n{'='*70}")
    print(f"DONE. {len(ds)-len(failed)}/{len(ds)} docs ingested into corpus2fixed.")
    if failed:
        print(f"Failed: {failed}")


if __name__ == "__main__":
    main()
