"""Text normalization engine for extracted document content."""

import re
from typing import Optional
import unicodedata


class TextNormalizer:
    """Provides consistent, non-destructive text cleaning for document content."""

    # Matches null bytes and unwanted control characters except tab and newline
    _CONTROL_CHARS_REGEX = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

    # Matches sequences of 3 or more newlines
    _EXCESSIVE_NEWLINES_REGEX = re.compile(r"\n{3,}")

    # Matches multiple horizontal whitespace characters (spaces and tabs)
    _HORIZONTAL_WHITESPACE_REGEX = re.compile(r"[^\S\n\r]+")

    @classmethod
    def normalize_text(cls, text: str) -> str:
        """Apply non-destructive cleaning to text.

        Preserves semantic meaning, punctuation, casing, and sentence structure
        while removing extraction noise and whitespace inconsistencies.
        """
        if not text:
            return ""

        # 1. Normalize Unicode representations (NFKC handles compatibility characters)
        normalized = unicodedata.normalize("NFKC", text)

        # 2. Replace non-breaking spaces and special zero-width spaces
        normalized = normalized.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "")

        # 3. Standardize line endings to standard Unix LF (\n)
        normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")

        # 4. Remove unprintable control characters
        normalized = cls._CONTROL_CHARS_REGEX.sub("", normalized)

        # 5. Clean trailing whitespace on individual lines
        lines = [cls._HORIZONTAL_WHITESPACE_REGEX.sub(" ", line).strip() for line in normalized.split("\n")]
        normalized = "\n".join(lines)

        # 6. Collapse excessive blank lines (limit to double newline for paragraph separation)
        normalized = cls._EXCESSIVE_NEWLINES_REGEX.sub("\n\n", normalized)

        return normalized.strip()

    @classmethod
    def clean_section_title(cls, title: Optional[str]) -> Optional[str]:
        """Normalize section/heading title."""
        if not title:
            return None
        cleaned = cls._HORIZONTAL_WHITESPACE_REGEX.sub(" ", title).strip()
        # Remove leading markdown heading markers from title
        cleaned = re.sub(r"^#+\s*", "", cleaned)
        return cleaned.strip() or None
