"""
pipeline.py

Full PageIndex RAG pipeline — tree search + GPT answer generation.

Multi-document aware: when no `pdf_path` is passed, loads all cached trees from
data/pageindex/ and routes each query to the most relevant tree(s) via a GPT
selection call before tree-walk.

Produces the same output format as Normal RAG so both can be compared
side by side in the evaluation framework.
"""

import os
import re
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

from .tree_builder import TreeBuilder, TREE_OUTPUT_DIR
from .tree_retriever import TreeRetriever


DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")

# How many docs the tree-selection LLM may pick per query
MAX_DOCS_PER_QUERY = 2


@dataclass
class PageIndexSource:
    """A single retrieved source from PageIndex with full provenance."""
    node_id:     str
    doc_name:    str
    section:     str
    summary:     str
    page_number: int   # start page
    start_page:  int
    end_page:    int
    text:        str


@dataclass
class PageIndexResult:
    """Full result from the PageIndex pipeline for one query."""
    query:              str
    sources:            list[PageIndexSource]
    selected_docs:      list[str] = field(default_factory=list)
    latency_select_ms:  float = 0.0
    latency_tree_ms:    float = 0.0
    latency_total_ms:   float = 0.0


class PageIndexPipeline:
    """
    PageIndex RAG pipeline.

    Multi-tree mode (default):
        pipeline = PageIndexPipeline()        # loads all trees from data/pageindex/
        result = pipeline.retrieve(query)     # LLM picks tree(s), then tree-walk

    Single-tree mode (backward compat / CLI):
        pipeline = PageIndexPipeline(pdf_path="data/documents/.../Some.pdf")
        result = pipeline.retrieve(query)     # just runs against that one tree
    """

    def __init__(
        self,
        pdf_path: str | None = None,
        force_rebuild: bool = False,
        max_depth: int | None = None,
        tree_dir: str | Path | None = None,
        docs_root: str | Path | None = None,
    ) -> None:
        self.trees: dict[str, dict] = {}          # doc_name → tree (list of nodes)
        self.pdf_paths: dict[str, str] = {}       # doc_name → original PDF path
        self._doc_descriptions: dict[str, str] = {}  # doc_name → routing sentence
        self._select_client: AzureOpenAI | None = None
        self.max_depth: int | None = max_depth     # tree depth limit for ablation
        # Per-corpus isolation: corpus 2 passes tree_dir=data/pageindex_corpus2 +
        # docs_root=data/document2 so it never loads corpus-1 trees/PDFs. Defaults
        # to corpus 1's locations.
        self._tree_dir = Path(tree_dir) if tree_dir else TREE_OUTPUT_DIR
        self._docs_root = Path(docs_root) if docs_root else Path("data/document1")

        builder = TreeBuilder(output_dir=self._tree_dir)

        if pdf_path is not None:
            # Single-tree mode — build or load just this one
            doc_name = Path(pdf_path).stem
            print(f"Loading PageIndex tree for: {doc_name}")
            try:
                self.trees[doc_name] = builder.load(pdf_path)
            except FileNotFoundError:
                print("No cached tree found — building now (this takes a few minutes)...")
                self.trees[doc_name] = builder.build(pdf_path, force_rebuild=force_rebuild)
            self.pdf_paths[doc_name] = pdf_path
            print(f"Tree loaded — {len(self.trees[doc_name])} top-level nodes")
        else:
            # Multi-tree mode — discover all cached trees
            self._discover_all_trees()
            if not self.trees:
                raise RuntimeError(
                    f"No cached trees found in {TREE_OUTPUT_DIR}. "
                    "Run TreeBuilder.build(pdf_path) for at least one PDF first."
                )
            self._build_descriptions()

        self.retriever = TreeRetriever()

    def retrieve(self, query: str, top_k: int = 5) -> PageIndexResult:
        """
        Run the full PageIndex retrieval for a query.

        Args:
            query:  User query
            top_k:  Number of nodes to retrieve (total across selected docs)

        Returns:
            PageIndexResult with sources + timing + which docs were selected
        """
        t_start = time.time()

        # Step A — pick which tree(s) to search
        if len(self.trees) == 1:
            selected_docs = list(self.trees.keys())
            select_ms = 0.0
        else:
            t_sel_start = time.time()
            selected_docs = self._select_trees(query)
            select_ms = (time.time() - t_sel_start) * 1000

        # Step B — tree-walk each selected tree with per-doc allocation
        # Each selected doc gets ceil(top_k / N) slots, then we clip overall.
        # This prevents one doc from consuming all top_k slots even when 2+ are selected.
        per_doc_k = max(1, (top_k + len(selected_docs) - 1) // len(selected_docs))

        t_tree_start = time.time()
        raw_results: list[dict] = []
        for doc_name in selected_docs:
            tree = self.trees[doc_name]
            pdf_path = self.pdf_paths[doc_name]
            per_doc = self.retriever.search(
                query=query,
                tree=tree,
                pdf_path=pdf_path,
                top_k=per_doc_k,
                max_depth=self.max_depth,
            )
            raw_results.extend(per_doc)
        tree_ms = (time.time() - t_tree_start) * 1000

        # Step C — clip to top_k overall (now from a balanced per-doc pool)
        raw_results = raw_results[:top_k]

        sources = [
            PageIndexSource(
                node_id=r["node_id"],
                doc_name=r["doc_name"],
                section=r["section"],
                summary=r["summary"],
                page_number=r["page_number"],
                start_page=r["start_page"],
                end_page=r["end_page"],
                text=r["text"],
            )
            for r in raw_results
        ]

        total_ms = (time.time() - t_start) * 1000

        return PageIndexResult(
            query=query,
            sources=sources,
            selected_docs=selected_docs,
            latency_select_ms=round(select_ms, 2),
            latency_tree_ms=round(tree_ms, 2),
            latency_total_ms=round(total_ms, 2),
        )

    # ------------------------------------------------------------------
    # Multi-tree discovery & routing
    # ------------------------------------------------------------------

    def _discover_all_trees(self) -> None:
        """Load every cached *_tree.json from the corpus's tree dir."""
        print(f"Discovering PageIndex trees in {self._tree_dir}...")
        if not self._tree_dir.exists():
            return

        builder = TreeBuilder(output_dir=self._tree_dir)
        for tree_file in sorted(self._tree_dir.glob("*_tree.json")):
            doc_name = tree_file.stem.removesuffix("_tree")
            pdf_path = self._find_pdf(doc_name)
            if pdf_path is None:
                print(f"  WARN: no PDF found for tree {doc_name!r} — skipping")
                continue
            try:
                tree = builder.load(pdf_path)
            except FileNotFoundError:
                continue
            self.trees[doc_name] = tree
            self.pdf_paths[doc_name] = pdf_path
            print(f"  Loaded: {doc_name} ({len(tree)} top-level nodes)")

    def _find_pdf(self, doc_name: str) -> str | None:
        """Locate the PDF whose stem matches doc_name, scanning the corpus docs root."""
        if not self._docs_root.exists():
            return None
        for pdf in self._docs_root.rglob(f"{doc_name}.pdf"):
            return str(pdf)
        return None

    def _select_trees(self, query: str, max_docs: int = MAX_DOCS_PER_QUERY) -> list[str]:
        """
        Use GPT to pick which doc(s) most likely contain the answer.
        Returns a list of doc_names; falls back to all docs on parse failure.
        """
        if len(self.trees) <= 1:
            return list(self.trees.keys())

        # Routing signal: one-sentence description (the gist) + the FULL list of
        # section titles (the specifics) per doc. The 2026-05-18 diagnostic
        # showed a description-only signal still misrouted Q2/Q4 — a one-line
        # summary of a 145-page handbook washes out that FH *also* has an
        # "International Initiatives" section and ECP *also* has an "Office of
        # Research and Sponsored Projects (ORSP)" section. Exposing the literal
        # section titles lets shared-entity / conflict-probe queries match the
        # second relevant doc directly. Stays vectorless.
        listings: list[str] = []
        for doc_name, tree in self.trees.items():
            brief = self._doc_descriptions.get(doc_name, "")
            if not brief and tree and isinstance(tree[0], dict):
                brief = (tree[0].get("summary") or "")[:400]
            toc = "\n".join(self._toc_titles(tree))[:8000]
            listings.append(
                f"Document: {doc_name}\nDescription: {brief}\nSection titles:\n{toc}"
            )
        docs_block = "\n\n".join(listings)

        prompt = (
            "Decide which document(s) can help answer the user question. A "
            "document is relevant if its description OR ANY of its section "
            "titles relates to the question. The same topic often appears in "
            "more than one document — include EVERY document that has at least "
            f"one relevant section, not just the most obvious one. Pick between "
            f"1 and {max_docs} documents.\n\n"
            f"User question:\n{query}\n\n"
            f"Available documents:\n{docs_block}\n\n"
            'Return ONLY this JSON: {"docs": ["doc name 1", ...]}\n'
            'Use the exact document name shown after "Document:".'
        )

        try:
            response = self._get_client().chat.completions.create(
                model=DEPLOYMENT,
                messages=[
                    {"role": "system", "content": "You route queries to the most relevant documents. Return JSON only."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                max_completion_tokens=300,
            )
            raw = response.choices[0].message.content.strip()
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE)
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if not match:
                return list(self.trees.keys())[:max_docs]
            parsed = json.loads(match.group(0))
            picked = [d for d in parsed.get("docs", []) if d in self.trees][:max_docs]
            return picked if picked else list(self.trees.keys())[:max_docs]
        except Exception as e:
            print(f"  [WARN] tree selection failed: {e} — falling back to all docs")
            return list(self.trees.keys())[:max_docs]

    # ------------------------------------------------------------------
    # Doc Search by Description — routing signal generation
    # ------------------------------------------------------------------

    def _toc_titles(
        self,
        tree: list[dict],
        depth: int = 0,
        _acc: list[str] | None = None,
    ) -> list[str]:
        """
        Flatten every node's title into an indented list (titles only, no
        summary/text). This is the high-specificity half of the routing signal:
        literal section names the router can match a query against directly.
        """
        if _acc is None:
            _acc = []
        for node in tree:
            if not isinstance(node, dict):
                continue
            title = (node.get("title") or "").strip()
            if title:
                _acc.append(f"{'  ' * depth}- {title}")
            children = node.get("nodes")
            if children:
                self._toc_titles(children, depth + 1, _acc)
        return _acc

    def _build_descriptions(self) -> None:
        """
        Generate a one-sentence routing description for every discovered tree,
        fresh on every pipeline init.

        This is the VectifyAI "Doc Search by Description" routing signal: a
        whole-tree-derived sentence per document, NOT the first node's summary
        (which for the Faculty Handbook describes only the page-1 mission text).

        No disk cache: with temperature=0 the description is deterministic, so
        regenerating each init yields an identical sentence while removing any
        cache-staleness failure surface. A cost-optimized cached variant is
        recorded in 2026-05-18_pageindex-doc-description-routing (deferred —
        cost is explicitly not a constraint here; quality/correctness is).
        """
        for doc_name, tree in self.trees.items():
            desc = self._generate_description(doc_name, tree)
            if desc:
                self._doc_descriptions[doc_name] = desc
                print(f"  Description generated: {doc_name}")

    def _generate_description(self, doc_name: str, tree: list[dict]) -> str:
        """
        One LLM call: turn the whole top-level tree structure (every section
        title + summary, not just node 0) into a single routing sentence.
        Returns "" on failure so the caller falls back to the old signal.
        """
        toc_lines: list[str] = []
        for node in tree:
            if not isinstance(node, dict):
                continue
            title = (node.get("title") or "").strip()
            summary = (node.get("summary") or "").strip()[:200]
            toc_lines.append(f"- {title}: {summary}" if summary else f"- {title}")
        toc = "\n".join(toc_lines)[:3500]

        prompt = (
            "You are given the section structure of a document. Write ONE concise "
            "sentence (max 40 words) describing the full range of topics this "
            "document covers, so a router can decide when to consult it. "
            "Do not begin with 'This document'.\n\n"
            f"Document name: {doc_name}\n"
            f"Section structure:\n{toc}\n\n"
            "Reply with ONLY the one-sentence description."
        )

        try:
            response = self._get_client().chat.completions.create(
                model=DEPLOYMENT,
                messages=[
                    {"role": "system", "content": "You write one-sentence document descriptions for query routing."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                max_completion_tokens=120,
            )
            return response.choices[0].message.content.strip().replace("\n", " ")
        except Exception as e:
            print(f"  [WARN] description generation failed for {doc_name}: {e}")
            return ""

    def _get_client(self) -> AzureOpenAI:
        """Lazy-init the Azure OpenAI client for tree selection."""
        if self._select_client is None:
            self._select_client = AzureOpenAI(
                api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
            )
        return self._select_client

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------

    def print_results(self, result: PageIndexResult) -> None:
        """Pretty-print retrieval results."""
        print(f"\nQuery: {result.query}")
        if result.selected_docs:
            print(f"Selected docs: {', '.join(result.selected_docs)}")
        print(
            f"Timing: select={result.latency_select_ms:.0f}ms | "
            f"tree={result.latency_tree_ms:.0f}ms | total={result.latency_total_ms:.0f}ms"
        )
        print(f"Sources: {len(result.sources)}\n")
        for i, src in enumerate(result.sources, 1):
            print(f"[Source {i}] {src.doc_name} | Node {src.node_id} | Pages {src.start_page}-{src.end_page}")
            print(f"  Section: {src.section}")
            print(f"  Preview: {src.text[:200]}...")
            print()


if __name__ == "__main__":
    pipeline = PageIndexPipeline()
    result = pipeline.retrieve("What is the leave policy for faculty?", top_k=3)
    pipeline.print_results(result)
