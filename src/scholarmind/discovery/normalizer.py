"""Post-processing normalization for Paper objects."""

from __future__ import annotations

from scholarmind.discovery.schemas import Paper
from scholarmind.utils.text import clean_doi


def normalize_paper(paper: Paper) -> Paper:
    """Apply final cleanup to a Paper after connector parsing.

    Strips whitespace, cleans DOI format, and ensures consistency.
    Returns a new Paper instance.
    """
    data = paper.model_dump()

    # Clean title
    data["title"] = " ".join(data["title"].split()).strip()

    # Clean abstract
    data["abstract"] = " ".join(data["abstract"].split()).strip()

    # Clean DOI
    data["doi"] = clean_doi(data.get("doi"))

    # Clean authors
    data["authors"] = [a.strip() for a in data["authors"] if a.strip()]

    return Paper(**data)


def normalize_papers(papers: list[Paper]) -> list[Paper]:
    """Normalize a list of papers."""
    return [normalize_paper(p) for p in papers]