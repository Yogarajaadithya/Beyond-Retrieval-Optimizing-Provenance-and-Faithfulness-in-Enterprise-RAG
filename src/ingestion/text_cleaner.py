"""
text_cleaner.py

Cleans and normalizes raw text extracted from LlamaParse JSON.
Preserves semantic content while removing noise (extra whitespace,
broken unicode, PDF artifacts, etc.).
"""

import re
import unicodedata


class TextCleaner:
    """
    Applies a sequence of cleaning steps to raw text.

    Usage:
        cleaner = TextCleaner()
        clean = cleaner.clean("Some  messy   text...\n\n\n")
    """

    def clean(self, text: str) -> str:
        """Run all cleaning steps and return normalized text."""
        text = self._normalize_unicode(text)
        text = self._remove_pdf_artifacts(text)
        text = self._fix_whitespace(text)
        text = self._remove_empty_lines(text)
        return text.strip()

    # ------------------------------------------------------------------
    # Individual steps
    # ------------------------------------------------------------------

    def _normalize_unicode(self, text: str) -> str:
        """Normalize unicode to NFC form and replace common ligatures."""
        text = unicodedata.normalize("NFC", text)
        # Common PDF ligatures
        replacements = {
            "\ufb01": "fi",
            "\ufb02": "fl",
            "\ufb00": "ff",
            "\ufb03": "ffi",
            "\ufb04": "ffl",
            "\u2013": "-",   # en dash
            "\u2014": "-",   # em dash
            "\u2018": "'",   # left single quote
            "\u2019": "'",   # right single quote
            "\u201c": '"',   # left double quote
            "\u201d": '"',   # right double quote
            "\u00a0": " ",   # non-breaking space
        }
        for char, replacement in replacements.items():
            text = text.replace(char, replacement)
        return text

    def _remove_pdf_artifacts(self, text: str) -> str:
        """Remove common PDF extraction noise."""
        # Remove standalone page numbers (e.g. "- 5 -" or just "5" on its own line)
        text = re.sub(r"^\s*-\s*\d+\s*-\s*$", "", text, flags=re.MULTILINE)
        # Remove repeated dashes/underscores used as dividers
        text = re.sub(r"[-_]{4,}", "", text)
        # Remove null bytes
        text = text.replace("\x00", "")
        return text

    def _fix_whitespace(self, text: str) -> str:
        """Collapse multiple spaces/tabs into a single space."""
        # Multiple spaces → single space
        text = re.sub(r"[ \t]+", " ", text)
        # More than 2 newlines → 2 newlines (preserve paragraph breaks)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text

    def _remove_empty_lines(self, text: str) -> str:
        """Remove lines that contain only whitespace."""
        lines = text.splitlines()
        cleaned = [line for line in lines if line.strip()]
        return "\n".join(cleaned)


# ---------------------------------------------------------------------------
# Quick test / CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sample = "  Hello   world\ufb01le  \u2014  test\n\n\n\nSecond paragraph.  "
    cleaner = TextCleaner()
    print(repr(cleaner.clean(sample)))
