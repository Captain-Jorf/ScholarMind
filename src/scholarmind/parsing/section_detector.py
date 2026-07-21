"""Heuristic section detection for AI/ML papers."""

from __future__ import annotations

import re
from dataclasses import dataclass

from scholarmind.parsing.schemas import ParsedPage, ParsedSection
from scholarmind.utils.ids import make_uuid

# Canonical name -> keywords that should map to it.
_SECTION_ALIASES: dict[str, list[str]] = {
    "abstract": ["abstract"],
    "introduction": ["introduction", "intro"],
    "related_work": ["related work", "related works", "prior work", "background"],
    "method": [
        "method",
        "methods",
        "methodology",
        "approach",
        "proposed method",
        "our approach",
        "model",
    ],
    "experiments": [
        "experiments",
        "experimental setup",
        "experimental settings",
        "evaluation",
        "setup",
    ],
    "results": ["results", "findings"],
    "discussion": ["discussion"],
    "conclusion": ["conclusion", "conclusions", "concluding remarks"],
    "references": ["references", "bibliography"],
    "acknowledgments": ["acknowledgments", "acknowledgements"],
    "appendix": ["appendix", "supplementary material"],
}

_HEADING_NUM_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\s*[\.\)]?\s+(.+)$")
_MAX_HEADING_WORDS = 12


@dataclass
class _Heading:
    line: str
    canonical_name: str
    page_number: int
    confidence: float
    position_in_text: int


def detect_sections(pages: list[ParsedPage]) -> list[ParsedSection]:
    """Detect logical sections across a paper's pages.

    Uses global line indexing (no string find) so that identical lines
    cannot collide, and position ordering is always monotonic.
    """
    if not pages:
        return []

    # Global list of (line_text, page_number, global_line_index).
    all_lines: list[tuple[str, int, int]] = []
    for page in pages:
        for line in page.text.splitlines():
            all_lines.append((line, page.page_number, len(all_lines)))

    heading_positions: list[_Heading] = []
    for line, page_number, line_idx in all_lines:
        stripped = line.strip()
        if not stripped:
            continue
        heading = _classify_heading(stripped)
        if heading is None:
            continue
        canonical, confidence = heading
        heading_positions.append(
            _Heading(
                line=stripped,
                canonical_name=canonical,
                page_number=page_number,
                confidence=confidence,
                position_in_text=line_idx,
            )
        )

    return _slice_sections_by_lines(all_lines, pages, heading_positions)


def _classify_heading(line: str) -> tuple[str, float] | None:
    """Return (canonical_name, confidence) if the line looks like a heading."""
    if len(line.split()) > _MAX_HEADING_WORDS:
        return None

    normalized = line.lower().strip()
    normalized = re.sub(r"^\d+(\.\d+)*\s*[\.\)]?\s+", "", normalized)
    normalized = re.sub(r"[^a-z\s]", "", normalized).strip()

    if not normalized:
        return None

    match = _HEADING_NUM_RE.match(line)
    is_numbered = match is not None

    for canonical, aliases in _SECTION_ALIASES.items():
        for alias in aliases:
            if normalized == alias:
                return canonical, 0.95 if is_numbered else 0.85
            # Only allow startswith/endswith matches for multi-word aliases.
            # Single-word aliases like "background" or "model" would otherwise
            # match ordinary sentences beginning with those words.
            if " " in alias and (
                    normalized.startswith(alias + " ")
                    or normalized.endswith(" " + alias)
            ):
                return canonical, 0.75

    # Numbered heading with unknown name still marks a boundary.
    if is_numbered and len(line.split()) <= _MAX_HEADING_WORDS:
        return "other", 0.4

    return None


def _slice_sections_by_lines(
    all_lines: list[tuple[str, int, int]],
    pages: list[ParsedPage],
    headings: list[_Heading],
) -> list[ParsedSection]:
    """Slice sections using global line indices as boundaries."""
    if not headings:
        return []

    # Deduplicate by canonical name (keep first occurrence).
    seen: set[str] = set()
    unique: list[_Heading] = []
    for h in headings:
        if h.canonical_name == "other":
            unique.append(h)
            continue
        if h.canonical_name in seen:
            continue
        seen.add(h.canonical_name)
        unique.append(h)

    unique.sort(key=lambda h: h.position_in_text)

    sections: list[ParsedSection] = []
    for idx, heading in enumerate(unique):
        start_line = heading.position_in_text + 1  # skip the heading itself
        end_line = (
            unique[idx + 1].position_in_text
            if idx + 1 < len(unique)
            else len(all_lines)
        )
        body_lines = [ln for ln, _, _ in all_lines[start_line:end_line]]
        text = "\n".join(body_lines).strip()
        if not text:
            continue
        page_start = heading.page_number
        page_end = (
            unique[idx + 1].page_number - 1
            if idx + 1 < len(unique)
            else pages[-1].page_number
        )
        page_end = max(page_start, page_end)
        sections.append(
            ParsedSection(
                section_id=make_uuid(),
                section_name=heading.canonical_name,
                section_index=idx,
                text=text,
                page_start=page_start,
                page_end=page_end,
                confidence=heading.confidence,
            )
        )
    return sections