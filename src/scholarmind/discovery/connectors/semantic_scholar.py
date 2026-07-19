"""Semantic Scholar API connector for paper discovery."""

from __future__ import annotations

import time

from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from scholarmind.config import get_settings
from scholarmind.discovery.connectors.base import BaseConnector
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.utils.http import build_client
from scholarmind.utils.ids import make_uuid
from scholarmind.utils.text import clean_doi

S2_API_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
S2_FIELDS = "title,authors,year,abstract,externalIds,citationCount,openAccessPdf,venue,url"
POLITE_DELAY = 1.1  # just above 1 req/s for keyless access


class SemanticScholarConnector(BaseConnector):
    """Connector for the Semantic Scholar Academic Graph API."""

    @property
    def source_name(self) -> str:
        return "semantic_scholar"

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        """Search Semantic Scholar for papers matching the query."""
        try:
            data = self._fetch(query, limit)
            papers = self._parse(data)
            logger.info(
                f"Semantic Scholar returned {len(papers)} papers for '{query}'"
            )
            return papers
        except Exception as exc:
            logger.warning(f"Semantic Scholar search failed: {exc}")
            return []

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, OSError)),
        reraise=True,
    )
    def _fetch(self, query: str, limit: int) -> dict:
        """Fetch JSON from the Semantic Scholar API."""
        params = {
            "query": query,
            "limit": min(limit, 100),
            "fields": S2_FIELDS,
        }
        headers = {}
        api_key = get_settings().semantic_scholar_api_key
        if api_key:
            headers["x-api-key"] = api_key

        with build_client(timeout=30.0, headers=headers) as client:
            resp = client.get(S2_API_URL, params=params)
            resp.raise_for_status()
        time.sleep(POLITE_DELAY)
        return resp.json()

    def _parse(self, data: dict) -> list[Paper]:
        """Parse Semantic Scholar JSON response into Paper objects."""
        items = data.get("data") or []
        papers: list[Paper] = []
        for item in items:
            try:
                papers.append(self._item_to_paper(item))
            except Exception as exc:
                logger.debug(f"Skipping malformed S2 item: {exc}")
        return papers

    @staticmethod
    def _item_to_paper(item: dict) -> Paper:
        """Convert a single Semantic Scholar result to a Paper."""
        ext_ids = item.get("externalIds") or {}
        doi = clean_doi(ext_ids.get("DOI"))
        arxiv_id = ext_ids.get("ArXiv")

        authors = [
            a.get("name", "") for a in (item.get("authors") or [])
        ]

        oa_pdf = item.get("openAccessPdf") or {}
        pdf_url = oa_pdf.get("url")
        is_oa = pdf_url is not None

        landing = item.get("url", "")
        if not landing and doi:
            landing = f"https://doi.org/{doi}"

        return Paper(
            id=make_uuid(),
            source=PaperSource.SEMANTIC_SCHOLAR,
            source_id=item.get("paperId", ""),
            doi=doi,
            arxiv_id=arxiv_id,
            title=item.get("title", "Untitled"),
            authors=authors,
            year=item.get("year"),
            venue=item.get("venue") or None,
            abstract=item.get("abstract") or "",
            citation_count=item.get("citationCount"),
            url_landing=landing,
            url_pdf=pdf_url,
            is_open_access=is_oa,
            status=PaperStatus.DISCOVERED,
        )