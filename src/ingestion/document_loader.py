"""
document_loader.py

Reads LlamaParse JSON output and converts it into structured page/section
documents with full provenance metadata preserved.

Each output document carries:
    - doc_name, page_number, section, section_level
    - raw text and markdown text
    - bounding box info for text span tracking
"""

import json
import uuid
from pathlib import Path
from typing import Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

class TextSpan(BaseModel):
    """Bounding box / positional info for a single content item."""
    x: float
    y: float
    w: float
    h: float
    confidence: float = 1.0
    start_index: int = 0
    end_index: int = 0


class PageItem(BaseModel):
    """A single content block on a page (heading, text, table, etc.)."""
    type: str                          # "heading", "text", "table", etc.
    value: str                         # plain text
    md: str                            # markdown version
    level: int | None = None           # heading level (1, 2, 3) or None
    bbox: list[TextSpan] = Field(default_factory=list)


class PageDocument(BaseModel):
    """One page from the source PDF with all its items and provenance."""
    doc_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    doc_name: str
    page_number: int
    page_width: float
    page_height: float
    items: list[PageItem]
    # Resolved during loading — the active section heading at this page
    section: str = ""
    section_level: int = 0


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

class DocumentLoader:
    """
    Loads a LlamaParse JSON file and returns a list of PageDocument objects.

    Usage:
        loader = DocumentLoader("data/documents/Faculty Handbook.json")
        pages = loader.load()
    """

    def __init__(self, json_path: str | Path) -> None:
        self.json_path = Path(json_path)

    def load(self) -> list[PageDocument]:
        """
        Parse the LlamaParse JSON and return one PageDocument per page.
        Section headings are tracked across pages so every page knows
        which section it belongs to.
        """
        with open(self.json_path, "r", encoding="utf-8") as f:
            raw: dict[str, Any] = json.load(f)

        pages_raw = raw.get("pages", [])
        doc_name = self.json_path.stem  # e.g. "Faculty Handbook"

        pages: list[PageDocument] = []
        current_section = ""
        current_section_level = 0

        for page_raw in pages_raw:
            if not page_raw.get("success", True):
                continue

            items = self._parse_items(page_raw.get("items", []))

            # Update the running section from any heading on this page
            for item in items:
                if item.type == "heading" and item.level is not None:
                    current_section = item.value
                    current_section_level = item.level

            page = PageDocument(
                doc_name=doc_name,
                page_number=page_raw["page_number"],
                page_width=page_raw.get("page_width", 0.0),
                page_height=page_raw.get("page_height", 0.0),
                items=items,
                section=current_section,
                section_level=current_section_level,
            )
            pages.append(page)

        return pages

    def _parse_items(self, raw_items: list[dict]) -> list[PageItem]:
        """Convert raw item dicts into typed PageItem objects."""
        items: list[PageItem] = []
        for raw in raw_items:
            bbox_list = [
                TextSpan(
                    x=b.get("x", 0),
                    y=b.get("y", 0),
                    w=b.get("w", 0),
                    h=b.get("h", 0),
                    confidence=b.get("confidence", 1.0),
                    start_index=b.get("start_index", 0),
                    end_index=b.get("end_index", 0),
                )
                for b in raw.get("bbox", [])
            ]
            items.append(
                PageItem(
                    type=raw.get("type", "text"),
                    value=raw.get("value", ""),
                    md=raw.get("md", ""),
                    level=raw.get("level", None),
                    bbox=bbox_list,
                )
            )
        return items


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "data/documents/Faculty Handbook.json"
    loader = DocumentLoader(path)
    pages = loader.load()

    print(f"Loaded {len(pages)} pages from '{path}'")
    for p in pages[:3]:
        print(f"\n  Page {p.page_number} | Section: '{p.section}' (level {p.section_level})")
        print(f"  Items: {len(p.items)}")
        for item in p.items[:3]:
            print(f"    [{item.type}] {item.value[:80]}")
