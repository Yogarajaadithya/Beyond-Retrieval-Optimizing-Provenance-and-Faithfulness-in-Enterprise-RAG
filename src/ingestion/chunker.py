"""
chunker.py

Four chunking strategies that all produce provenance-rich chunks.
Every chunk carries: doc_name, page_number, section, char_start, char_end.

Strategies:
    1. fixed        — split by character count with overlap
    2. section      — one chunk per section (heading-bounded)
    3. hierarchical — respects heading hierarchy, splits large sections
    4. semantic     — splits at natural semantic boundaries using Azure embeddings
"""

import os
import uuid
import re
import numpy as np
from enum import Enum
from pydantic import BaseModel, Field
from openai import AzureOpenAI
from dotenv import load_dotenv
from src.ingestion.document_loader import PageDocument
from src.ingestion.text_cleaner import TextCleaner

load_dotenv()


# ---------------------------------------------------------------------------
# LlamaParse item-text extraction
# ---------------------------------------------------------------------------
# LlamaParse leaves `value` EMPTY for several item types and puts the content
# only in `md`. Reading `value` alone silently drops that content at ingestion —
# measured at 16% of items / 151k chars on corpus 1 and 12% / 55k chars on
# corpus 2, including 184 + 79 `list` items. In policy documents bulleted lists
# are where the obligations live ("must", "shall", eligibility, prohibitions),
# so this was a material loss. PageIndex was unaffected (it reads the PDF
# directly), which made the cross-paradigm comparison asymmetric.
# Fix: fall back to `md` for CONTENT types; keep excluding page furniture
# (header/footer) and image captions (known LlamaParse noise).
_MD_FALLBACK_TYPES = {"list", "table", "text", "paragraph", "heading", "title"}
_MD_EXCLUDED_TYPES = {"header", "footer", "image", "link"}

_MD_TABLE_PIPE = re.compile(r"\s*\|\s*")
_MD_LEADING = re.compile(r"^[ \t]*(?:[*\-+•]|\d+[.)]|#{1,6}|>)+[ \t]*", re.M)
_MD_EMPHASIS = re.compile(r"(\*\*|__|\*|_|`|~~)")
_MD_TABLE_RULE = re.compile(r"^[\s|:\-]+$", re.M)
_MD_HTML = re.compile(r"</?[a-zA-Z][^>]*>")


def strip_markdown(md: str) -> str:
    """Flatten LlamaParse markdown to clean prose for embedding/BM25."""
    t = _MD_HTML.sub("", md or "")
    t = _MD_TABLE_RULE.sub(" ", t)
    t = _MD_LEADING.sub("", t)
    t = _MD_TABLE_PIPE.sub(" ", t)
    t = _MD_EMPHASIS.sub("", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def item_text(item) -> str:
    """Usable text for a PageItem: `value`, falling back to `md` for content types.

    Returns "" for page furniture (header/footer) and images, which carry no
    retrievable content and previously polluted results as caption noise.
    """
    value = (getattr(item, "value", "") or "").strip()
    if value:
        return value
    itype = (getattr(item, "type", "") or "").lower()
    if itype in _MD_EXCLUDED_TYPES:
        return ""
    if itype in _MD_FALLBACK_TYPES or not itype:
        return strip_markdown(getattr(item, "md", "") or "")
    return ""


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

class ChunkStrategy(str, Enum):
    FIXED = "fixed"
    SECTION = "section"
    HIERARCHICAL = "hierarchical"
    SEMANTIC = "semantic"


class Chunk(BaseModel):
    """A single provenance-rich text chunk ready for indexing."""
    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    doc_name: str
    page_number: int
    section: str
    section_level: int
    text: str
    char_start: int
    char_end: int
    chunk_index: int
    strategy: ChunkStrategy


# ---------------------------------------------------------------------------
# Chunker
# ---------------------------------------------------------------------------

class Chunker:
    """
    Converts a list of PageDocuments into chunks using the chosen strategy.

    Args:
        strategy:      One of ChunkStrategy.FIXED / SECTION / HIERARCHICAL / SEMANTIC
        chunk_size:    Max characters per chunk (used by FIXED, HIERARCHICAL, SEMANTIC)
        chunk_overlap: Overlap in characters between consecutive FIXED chunks
        breakpoint_threshold: Cosine distance threshold for semantic splits (0-1)

    Usage:
        chunker = Chunker(strategy=ChunkStrategy.SEMANTIC)
        chunks = chunker.chunk(pages)
    """

    def __init__(
        self,
        strategy: ChunkStrategy = ChunkStrategy.HIERARCHICAL,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        breakpoint_threshold: float = 0.3,
    ) -> None:
        self.strategy = strategy
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.breakpoint_threshold = breakpoint_threshold
        self.cleaner = TextCleaner()
        self._embed_client: AzureOpenAI | None = None

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def chunk(self, pages: list[PageDocument]) -> list[Chunk]:
        """Dispatch to the chosen chunking strategy."""
        if self.strategy == ChunkStrategy.FIXED:
            return self._fixed_chunk(pages)
        elif self.strategy == ChunkStrategy.SECTION:
            return self._section_chunk(pages)
        elif self.strategy == ChunkStrategy.HIERARCHICAL:
            return self._hierarchical_chunk(pages)
        elif self.strategy == ChunkStrategy.SEMANTIC:
            return self._semantic_chunk(pages)
        else:
            raise ValueError(f"Unknown strategy: {self.strategy}")

    # ------------------------------------------------------------------
    # Strategy 1: Fixed-size chunking
    # ------------------------------------------------------------------

    def _fixed_chunk(self, pages: list[PageDocument]) -> list[Chunk]:
        """
        Split each page's text into fixed-size character windows with overlap.
        Provenance is tracked per page — char offsets are page-local.
        """
        chunks: list[Chunk] = []
        chunk_index = 0

        for page in pages:
            page_text = self._page_to_text(page)
            page_text = self.cleaner.clean(page_text)
            if not page_text:
                continue

            start = 0
            while start < len(page_text):
                end = min(start + self.chunk_size, len(page_text))
                chunks.append(Chunk(
                    doc_name=page.doc_name,
                    page_number=page.page_number,
                    section=page.section,
                    section_level=page.section_level,
                    text=page_text[start:end],
                    char_start=start,
                    char_end=end,
                    chunk_index=chunk_index,
                    strategy=ChunkStrategy.FIXED,
                ))
                chunk_index += 1
                if end == len(page_text):
                    break
                start = end - self.chunk_overlap

        return chunks

    # ------------------------------------------------------------------
    # Strategy 2: Section-based chunking
    # ------------------------------------------------------------------

    def _section_chunk(self, pages: list[PageDocument]) -> list[Chunk]:
        """
        Accumulate text until the section heading changes, then emit a chunk.
        Each chunk = one logical section (may span multiple pages).
        """
        chunks: list[Chunk] = []
        chunk_index = 0
        current_section = ""
        current_section_level = 0
        current_start_page = 1
        buffer: list[str] = []
        doc_name = pages[0].doc_name if pages else ""

        def flush() -> None:
            nonlocal chunk_index
            text = self.cleaner.clean("\n".join(buffer))
            if not text:
                return
            chunks.append(Chunk(
                doc_name=doc_name,
                page_number=current_start_page,
                section=current_section,
                section_level=current_section_level,
                text=text,
                char_start=0,
                char_end=len(text),
                chunk_index=chunk_index,
                strategy=ChunkStrategy.SECTION,
            ))
            chunk_index += 1

        for page in pages:
            for item in page.items:
                if item.type == "heading" and item.level is not None:
                    if buffer:
                        flush()
                        buffer.clear()
                    current_section = item_text(item)
                    current_section_level = item.level
                    current_start_page = page.page_number
                else:
                    text = self.cleaner.clean(item_text(item))
                    if text:
                        buffer.append(text)

        if buffer:
            flush()

        return chunks

    # ------------------------------------------------------------------
    # Strategy 3: Hierarchical chunking
    # ------------------------------------------------------------------

    def _hierarchical_chunk(self, pages: list[PageDocument]) -> list[Chunk]:
        """
        Section-aware chunking that splits large sections into smaller
        fixed-size sub-chunks while preserving section metadata.
        """
        section_chunks = self._section_chunk(pages)
        final_chunks: list[Chunk] = []
        chunk_index = 0

        for sc in section_chunks:
            if len(sc.text) <= self.chunk_size:
                final_chunks.append(sc.model_copy(update={
                    "chunk_index": chunk_index,
                    "strategy": ChunkStrategy.HIERARCHICAL,
                }))
                chunk_index += 1
            else:
                text = sc.text
                start = 0
                while start < len(text):
                    end = min(start + self.chunk_size, len(text))
                    final_chunks.append(Chunk(
                        doc_name=sc.doc_name,
                        page_number=sc.page_number,
                        section=sc.section,
                        section_level=sc.section_level,
                        text=text[start:end],
                        char_start=start,
                        char_end=end,
                        chunk_index=chunk_index,
                        strategy=ChunkStrategy.HIERARCHICAL,
                    ))
                    chunk_index += 1
                    if end == len(text):
                        break
                    start = end - self.chunk_overlap

        return final_chunks

    # ------------------------------------------------------------------
    # Strategy 4: Semantic chunking
    # ------------------------------------------------------------------

    def _semantic_chunk(self, pages: list[PageDocument]) -> list[Chunk]:
        """
        Splits text at natural semantic boundaries by:
          1. Splitting pages into sentences
          2. Embedding each sentence via Azure OpenAI
          3. Finding breakpoints where cosine distance between consecutive
             sentence embeddings exceeds the threshold
          4. Grouping sentences between breakpoints into chunks
          5. Merging tiny chunks and splitting oversized ones
        """
        chunks: list[Chunk] = []
        chunk_index = 0

        for page in pages:
            page_text = self._page_to_text(page)
            page_text = self.cleaner.clean(page_text)
            if not page_text:
                continue

            sentences = self._split_sentences(page_text)
            if not sentences:
                continue

            # Embed all sentences in one batch
            embeddings = self._embed_batch(sentences)

            # Find semantic breakpoints
            breakpoints = self._find_breakpoints(embeddings)

            # Group sentences into chunks at breakpoints
            groups = self._group_sentences(sentences, breakpoints)

            # Build Chunk objects
            char_cursor = 0
            for group_text in groups:
                group_text = group_text.strip()
                if not group_text:
                    continue

                # Find position in original page text
                char_start = page_text.find(group_text, char_cursor)
                if char_start == -1:
                    char_start = char_cursor
                char_end = char_start + len(group_text)
                char_cursor = char_end

                # Split oversized groups
                if len(group_text) > self.chunk_size:
                    sub_start = 0
                    while sub_start < len(group_text):
                        sub_end = min(sub_start + self.chunk_size, len(group_text))
                        chunks.append(Chunk(
                            doc_name=page.doc_name,
                            page_number=page.page_number,
                            section=page.section,
                            section_level=page.section_level,
                            text=group_text[sub_start:sub_end],
                            char_start=char_start + sub_start,
                            char_end=char_start + sub_end,
                            chunk_index=chunk_index,
                            strategy=ChunkStrategy.SEMANTIC,
                        ))
                        chunk_index += 1
                        if sub_end == len(group_text):
                            break
                        sub_start = sub_end - self.chunk_overlap
                else:
                    chunks.append(Chunk(
                        doc_name=page.doc_name,
                        page_number=page.page_number,
                        section=page.section,
                        section_level=page.section_level,
                        text=group_text,
                        char_start=char_start,
                        char_end=char_end,
                        chunk_index=chunk_index,
                        strategy=ChunkStrategy.SEMANTIC,
                    ))
                    chunk_index += 1

        return chunks

    # ------------------------------------------------------------------
    # Semantic chunking helpers
    # ------------------------------------------------------------------

    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences using punctuation boundaries."""
        raw = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in raw if s.strip()]

    def _embed_batch(self, sentences: list[str]) -> list[list[float]]:
        """Embed a list of sentences using Azure OpenAI embeddings."""
        client = self._get_embed_client()
        deployment = os.getenv("AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT", "embeddings")

        # Azure has a max batch size of 16 — process in batches
        all_embeddings: list[list[float]] = []
        batch_size = 16
        for i in range(0, len(sentences), batch_size):
            batch = sentences[i : i + batch_size]
            response = client.embeddings.create(input=batch, model=deployment)
            all_embeddings.extend([item.embedding for item in response.data])

        return all_embeddings

    def _find_breakpoints(self, embeddings: list[list[float]]) -> list[int]:
        """
        Find indices where consecutive embedding cosine distance exceeds threshold.
        Returns list of sentence indices AFTER which a new chunk should start.
        """
        if len(embeddings) < 2:
            return []

        breakpoints = []
        for i in range(len(embeddings) - 1):
            a = np.array(embeddings[i])
            b = np.array(embeddings[i + 1])
            cosine_sim = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-10)
            cosine_dist = 1 - cosine_sim
            if cosine_dist > self.breakpoint_threshold:
                breakpoints.append(i)

        return breakpoints

    def _group_sentences(self, sentences: list[str], breakpoints: list[int]) -> list[str]:
        """Group sentences into chunks based on breakpoint indices."""
        groups: list[str] = []
        current_group: list[str] = []

        for i, sentence in enumerate(sentences):
            current_group.append(sentence)
            if i in breakpoints:
                groups.append(" ".join(current_group))
                current_group = []

        if current_group:
            groups.append(" ".join(current_group))

        return groups

    def _get_embed_client(self) -> AzureOpenAI:
        """Lazy-initialize Azure OpenAI client for embeddings."""
        if self._embed_client is None:
            self._embed_client = AzureOpenAI(
                api_key=os.getenv("AZURE_OPENAI_EMBEDDINGS_API_KEY"),
                api_version=os.getenv("AZURE_OPENAI_EMBEDDINGS_API_VERSION"),
                azure_endpoint=os.getenv("AZURE_OPENAI_EMBEDDINGS_ENDPOINT"),
            )
        return self._embed_client

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------

    def _page_to_text(self, page: PageDocument) -> str:
        """Concatenate all text items on a page into a single string."""
        parts = [t for t in (item_text(item) for item in page.items) if t.strip()]
        return "\n".join(parts)


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    from src.ingestion.document_loader import DocumentLoader

    path = sys.argv[1] if len(sys.argv) > 1 else "data/documents/Faculty Handbook.json"
    pages = DocumentLoader(path).load()

    for strategy in ChunkStrategy:
        chunker = Chunker(strategy=strategy, chunk_size=1000, chunk_overlap=200)
        chunks = chunker.chunk(pages)
        print(f"\nStrategy: {strategy.value} → {len(chunks)} chunks")
        for c in chunks[:2]:
            print(f"  [{c.chunk_index}] Page {c.page_number} | Section: '{c.section}' | chars {c.char_start}-{c.char_end}")
            print(f"    Preview: {c.text[:100]}...")
