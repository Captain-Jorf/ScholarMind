"""Text normalization utilities for deduplication and matching."""

import re
import unicodedata


def normalize_title(title: str) -> str:
    """Normalize a paper title for deduplication.

    Lowercases, strips accents, removes punctuation,
    and collapses whitespace.
    """
    text = title.lower().strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_doi(doi: str | None) -> str | None:
    """Normalize a DOI string. Returns None if empty."""
    if not doi:
        return None
    doi = doi.strip()
    doi = doi.replace("https://doi.org/", "").replace("http://doi.org/", "")
    return doi.lower() if doi else None


def truncate(text: str, max_length: int = 500) -> str:
    """Truncate text to max_length, adding ellipsis if needed."""
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."