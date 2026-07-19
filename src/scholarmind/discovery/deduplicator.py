"""Deduplicate papers merged from multiple sources."""

from __future__ import annotations

from loguru import logger

from scholarmind.discovery.schemas import Paper, PaperSource
from scholarmind.utils.text import normalize_title

# Source priority when merging duplicates.
# Higher value = preferred source for canonical metadata.
_SOURCE_PRIORITY: dict[PaperSource, int] = {
    PaperSource.OPENALEX: 3,
    PaperSource.SEMANTIC_SCHOLAR: 2,
    PaperSource.ARXIV: 1,
    PaperSource.UPLOAD: 0,
}


def deduplicate_papers(papers: list[Paper]) -> list[Paper]:
    """Deduplicate a list of Paper objects across sources.

    Strategy (in order):
      1. Same normalized DOI -> duplicates
      2. Same arxiv_id -> duplicates
      3. Same (normalized_title, year) -> duplicates

    When duplicates are found, fields are merged, and the entry from
    the highest-priority source is used as the base.
    """
    if not papers:
        return []

    buckets: dict[str, list[Paper]] = {}

    for paper in papers:
        key = _bucket_key(paper)
        buckets.setdefault(key, []).append(paper)

    merged: list[Paper] = []
    for group in buckets.values():
        if len(group) == 1:
            merged.append(group[0])
        else:
            merged.append(_merge_group(group))

    logger.info(
        f"Deduplicated {len(papers)} -> {len(merged)} papers "
        f"(removed {len(papers) - len(merged)})"
    )
    return merged


def _bucket_key(paper: Paper) -> str:
    """Return a stable bucket key for grouping duplicates."""
    if paper.doi:
        return f"doi:{paper.doi}"
    if paper.arxiv_id:
        return f"arxiv:{paper.arxiv_id}"
    normalized = normalize_title(paper.title)
    year = paper.year if paper.year else "unknown"
    return f"title:{normalized}|year:{year}"


def _merge_group(group: list[Paper]) -> Paper:
    """Merge a group of duplicate Papers into one canonical Paper."""
    group_sorted = sorted(
        group,
        key=lambda p: _SOURCE_PRIORITY.get(p.source, -1),
        reverse=True,
    )
    base = group_sorted[0]
    data = base.model_dump()

    for other in group_sorted[1:]:
        # Fill in fields that base is missing
        if not data.get("doi") and other.doi:
            data["doi"] = other.doi
        if not data.get("arxiv_id") and other.arxiv_id:
            data["arxiv_id"] = other.arxiv_id
        if not data.get("abstract") and other.abstract:
            data["abstract"] = other.abstract
        if not data.get("url_pdf") and other.url_pdf:
            data["url_pdf"] = other.url_pdf
            data["is_open_access"] = True
        if not data.get("venue") and other.venue:
            data["venue"] = other.venue
        if data.get("citation_count") is None and other.citation_count is not None:
            data["citation_count"] = other.citation_count
        if not data.get("year") and other.year:
            data["year"] = other.year

    return Paper(**data)