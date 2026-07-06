"""
tree_builder.py

Builds a PageIndex hierarchical tree from a PDF file.

The tree is a JSON structure where each node represents a section of the document
with title, start_index (page), end_index (page), node_id, and summary.
Saved to data/pageindex/ and reused for all queries — build once.
"""

import os
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))

from .page_index import page_index_main, config

TREE_OUTPUT_DIR = Path("data/pageindex")


class TreeBuilder:
    """
    Builds and saves a PageIndex tree from a PDF.

    Usage:
        builder = TreeBuilder()
        tree = builder.build("data/documents/Faculty Handbook.pdf")
        # Saves to data/pageindex/Faculty Handbook_tree.json
    """

    def __init__(self, model: str | None = None, output_dir: Path | str | None = None) -> None:
        self.model = model or os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-5.4")
        # Per-corpus tree isolation: corpus 2 passes its own dir (e.g. data/pageindex_corpus2)
        # so its trees never mix with corpus 1's in data/pageindex. Defaults to corpus 1.
        self.output_dir = Path(output_dir) if output_dir else TREE_OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def build(self, pdf_path: str, force_rebuild: bool = False) -> list[dict]:
        """
        Build (or load cached) PageIndex tree for a PDF.

        Args:
            pdf_path:      Path to the PDF file
            force_rebuild: Rebuild even if cached tree exists

        Returns:
            Tree structure as a list of top-level node dicts.
        """
        pdf_path = Path(pdf_path)
        tree_path = self._tree_path(pdf_path)

        if tree_path.exists() and not force_rebuild:
            print(f"Loading cached tree from {tree_path}")
            with open(tree_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # PageIndex returns {doc_name, structure} — extract the node list
            return data["structure"] if isinstance(data, dict) and "structure" in data else data

        print(f"Building PageIndex tree for: {pdf_path.name}")
        print(f"  Model: {self.model}")
        print(f"  This may take a few minutes (GPT calls)...")

        opt = config(
            model=self.model,
            toc_check_page_num=20,
            max_page_num_each_node=10,
            max_token_num_each_node=20000,
            if_add_node_id="yes",
            if_add_node_summary="yes",
            if_add_doc_description="no",
            if_add_node_text="no",
        )

        tree = page_index_main(str(pdf_path), opt)

        with open(tree_path, "w", encoding="utf-8") as f:
            json.dump(tree, f, indent=2, ensure_ascii=False)

        print(f"Tree saved to: {tree_path}")
        return tree

    def load(self, pdf_path: str) -> list[dict]:
        """Load a previously built tree. Raises FileNotFoundError if not found."""
        tree_path = self._tree_path(Path(pdf_path))
        if not tree_path.exists():
            raise FileNotFoundError(
                f"No cached tree at {tree_path}. Run build() first."
            )
        with open(tree_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data["structure"] if isinstance(data, dict) and "structure" in data else data

    def _tree_path(self, pdf_path: Path) -> Path:
        return self.output_dir / f"{pdf_path.stem}_tree.json"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default="data/documents/Faculty Handbook.pdf")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()

    builder = TreeBuilder()
    tree = builder.build(args.pdf, force_rebuild=args.rebuild)
    print(f"\nDone — {len(tree)} top-level nodes")
