"""Open-access PDF URL resolution for papers."""

from __future__ import annotations

from loguru import logger

from scholarmind.config import get_settings
from scholarmind.discovery.schemas import Paper
from scholarmind.utils.http import build_client


def resolve_oa_url(paper: Paper) -> Paper:
    """Ensure a paper has the best available open-access PDF URL.

    Order of attempts:
      1. Existing url_pdf if set
      2. arxiv_id -> arxiv.org pdf link
      3. Unpaywall (if email configured and DOI available)

    Returns the Paper (possibly with updated url_pdf and is_open_access).
    """
    if paper.url_pdf:
        return paper

    data = paper.model_dump()

    if paper.arxiv_id:
        data["url_pdf"] = f"https://arxiv.org/pdf/{paper.arxiv_id}.pdf"
        data["is_open_access"] = True
        return Paper(**data)

    email = get_settings().unpaywall_email
    if paper.doi and email:
        unpaywall_url = _try_unpaywall(paper.doi, email)
        if unpaywall_url:
            data["url_pdf"] = unpaywall_url
            data["is_open_access"] = True
            return Paper(**data)

    return paper


def _try_unpaywall(doi: str, email: str) -> str | None:
    """Query Unpaywall for an OA PDF URL. Returns None on failure."""
    try:
        url = f"https://api.unpaywall.org/v2/{doi}"
        with build_client(timeout=15.0) as client:
            resp = client.get(url, params={"email": email})
            resp.raise_for_status()
            data = resp.json()
        best = data.get("best_oa_location") or {}
        return best.get("url_for_pdf") or best.get("url")
    except Exception as exc:
        logger.debug(f"Unpaywall lookup failed for {doi}: {exc}")
        return None


def resolve_papers(papers: list[Paper]) -> list[Paper]:
    """Apply OA resolution to a list of papers."""
    return [resolve_oa_url(p) for p in papers]