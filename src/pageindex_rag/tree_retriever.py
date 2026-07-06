"""
tree_retriever.py

LLM-based tree search over a PageIndex tree.

Given a query and the tree structure, the LLM reasons over section titles
and summaries to identify which node_ids are most likely to contain the answer.
The actual page text is then fetched for those nodes.

Provenance is exact: every result carries page numbers (start_index, end_index).
"""

import os
import json
import PyPDF2
from pathlib import Path
from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()


class TreeRetriever:
    """
    Retrieves relevant sections from a PageIndex tree using LLM reasoning.

    Usage:
        retriever = TreeRetriever()
        results = retriever.search(query, tree, pdf_path, top_k=5)
    """

    def __init__(self) -> None:
        self.client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
            azure_endpoint=os.getenv("AZURE_OPENAI_API_BASE"),
        )
        self.model = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")
        # Cache PDF pages per path — avoid re-reading the PDF on every query
        self._pdf_cache: dict[str, list[str]] = {}

    def search(
        self,
        query: str,
        tree: list[dict],
        pdf_path: str,
        top_k: int = 5,
        max_depth: int | None = None,
    ) -> list[dict]:
        """
        Search the tree for nodes relevant to the query.

        Args:
            query:     User query
            tree:      PageIndex tree (list of top-level nodes)
            pdf_path:  Path to the original PDF (to extract page text)
            top_k:     Max number of nodes to return
            max_depth: Max tree depth shown to the LLM (None = unlimited).
                       Depth 0 = top-level nodes only; depth 1 = one level of
                       children; etc. Used for the retrieval-budget ablation:
                       shallower trees cost fewer tokens and run faster but may
                       miss deeply-nested sections.

        Returns:
            List of dicts with text + provenance (page numbers, section title, node_id).
        """
        # Step 1: Build a compact tree view (titles + summaries only, no text)
        compact_tree = self._compact_tree(tree, max_depth=max_depth)

        # Step 2: Ask LLM which node_ids are relevant
        node_ids = self._llm_select_nodes(query, compact_tree, top_k)

        if not node_ids:
            return []

        # Step 3: Get all nodes from tree as a flat list
        all_nodes = self._flatten_tree(tree)
        node_map = {n["node_id"]: n for n in all_nodes if "node_id" in n}

        # Step 4: Extract page text for selected nodes
        pdf_pages = self._load_pdf_pages(pdf_path)
        results = []

        for node_id in node_ids[:top_k]:
            node = node_map.get(node_id)
            if not node:
                continue

            start_page = node.get("start_index", 1)
            end_page = node.get("end_index", start_page)

            text = self._get_page_text(pdf_pages, start_page, end_page)

            results.append({
                "node_id":     node_id,
                "section":     node.get("title", ""),
                "summary":     node.get("summary", ""),
                "page_number": start_page,
                "start_page":  start_page,
                "end_page":    end_page,
                "text":        text,
                "doc_name":    Path(pdf_path).stem,
            })

        return results

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _llm_select_nodes(self, query: str, compact_tree: str, top_k: int) -> list[str]:
        """Ask the LLM to pick the most relevant node_ids from the tree."""
        prompt = f"""You are given a query and a document tree structure.
Find all nodes that are likely to contain the answer to the query.

Query: {query}

Document tree structure:
{compact_tree}

Reply ONLY in this JSON format:
{{
  "thinking": "<your reasoning about which nodes are relevant>",
  "node_list": ["node_id_1", "node_id_2", ...]
}}

Select at most {top_k} nodes. Prioritize the most specific relevant nodes.
Directly return the JSON. Do not output anything else."""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        raw = response.choices[0].message.content

        try:
            # Strip markdown code fences if present
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            data = json.loads(raw.strip())
            return data.get("node_list", [])
        except Exception:
            return []

    def _compact_tree(
        self,
        tree: list[dict],
        indent: int = 0,
        max_depth: int | None = None,
    ) -> str:
        """Build a compact text representation of the tree for the LLM prompt.

        max_depth controls how many child levels are shown (None = unlimited).
        Depth 0 = top-level nodes only; depth 1 = one child level; etc.
        """
        lines = []
        for node in tree:
            if not isinstance(node, dict):
                continue
            node_id = node.get("node_id", "?")
            title = node.get("title", "")
            summary = node.get("summary", "")
            start = node.get("start_index", "?")
            end = node.get("end_index", "?")
            prefix = "  " * indent
            summary_short = (summary[:100] + "...") if len(summary) > 100 else summary
            lines.append(f"{prefix}[{node_id}] {title} (pages {start}-{end}): {summary_short}")

            if node.get("nodes") and (max_depth is None or indent < max_depth):
                lines.append(self._compact_tree(node["nodes"], indent + 1, max_depth))

        return "\n".join(lines)

    def _flatten_tree(self, tree: list[dict]) -> list[dict]:
        """Flatten the nested tree into a list of all nodes."""
        nodes = []
        for node in tree:
            if not isinstance(node, dict):
                continue
            nodes.append(node)
            if node.get("nodes"):
                nodes.extend(self._flatten_tree(node["nodes"]))
        return nodes

    def _load_pdf_pages(self, pdf_path: str) -> list[str]:
        """Load all pages from PDF as a list of strings (1-indexed access via page-1).
        Caches the result so the PDF is only read once per process."""
        if pdf_path not in self._pdf_cache:
            reader = PyPDF2.PdfReader(pdf_path)
            self._pdf_cache[pdf_path] = [page.extract_text() or "" for page in reader.pages]
        return self._pdf_cache[pdf_path]

    def _get_page_text(self, pdf_pages: list[str], start_page: int, end_page: int) -> str:
        """Extract text for pages start_page to end_page (1-indexed, inclusive)."""
        text = ""
        for i in range(start_page - 1, min(end_page, len(pdf_pages))):
            text += f"[Page {i+1}]\n{pdf_pages[i]}\n\n"
        return text.strip()


if __name__ == "__main__":
    from src.pageindex_rag.tree_builder import TreeBuilder

    PDF = "data/documents/Faculty Handbook.pdf"

    builder = TreeBuilder()
    tree = builder.load(PDF)

    retriever = TreeRetriever()
    results = retriever.search(
        query="What is the leave policy for faculty?",
        tree=tree,
        pdf_path=PDF,
        top_k=3,
    )

    for i, r in enumerate(results, 1):
        print(f"\nResult {i} | Node: {r['node_id']} | Pages {r['start_page']}-{r['end_page']}")
        print(f"  Section: {r['section']}")
        print(f"  Text preview: {r['text'][:200]}...")
