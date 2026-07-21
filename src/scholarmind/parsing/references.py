"""Very light bibliographic reference extraction."""

from __future__ import annotations

import re

from scholarmind.parsing.schemas import ParsedReference, ParsedSection

_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
_REF_SPLIT_RE = re.compile(r"\n(?=\s*\[\d+\]|\s*\d+\.\s)")


def extract_references(sections: list[ParsedSection]) -> list[ParsedReference]:
    """Extract references from the 'references' section, if present."""
    for section in sections:
        if section.section_name == "references":
            return _split_references(section.text)
    return []


def _split_references(text: str) -> list[ParsedReference]:
    if not text.strip():
        return []
    entries = [e.strip() for e in _REF_SPLIT_RE.split(text) if e.strip()]
    refs: list[ParsedReference] = []
    for entry in entries:
        year_match = _YEAR_RE.search(entry)
        year = int(year_match.group(0)) if year_match else None
        refs.append(
            ParsedReference(
                raw_text=entry[:500],
                title=None,
                year=year,
            )
        )
    return refs