"""arXiv API connector for paper discovery."""

from __future__ import annotations

import time
from urllib.parse import quote

import feedparser
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from scholarmind.discovery.connectors.base import BaseConnector
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.utils.http import build_client
from scholarmind.utils.ids import make_uuid
from scholarmind.utils.text import clean_doi

ARXIV_API_URL = "http://export.arxiv.org/api/query"
POLITE_DELAY = 3.0  # seconds between requests


class ArxivConnector(BaseConnector):
    """Connector for the arXiv public API (Atom feed)."""

    @property
    def source_name(self) -> str:
        return "arxiv"

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        """Search arXiv for papers matching the query."""
        try:
            raw_xml = self._fetch(query, limit)
            papers = self._parse(raw_xml)
            logger.info(f"arXiv returned {len(papers)} papers for '{query}'")
            return papers
        except Exception as exc:
            logger.warning(f"arXiv search failed: {exc}")
            return []

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, OSError)),
        reraise=True,
    )
    def _fetch(self, query: str, limit: int) -> str:
        """Fetch raw Atom XML from the arXiv API."""
        params = {
            "search_query": f"all:{quote(query)}",
            "start": 0,
            "max_results": min(limit, 100),
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        with build_client(timeout=45.0) as client:
            resp = client.get(ARXIV_API_URL, params=params)
            resp.raise_for_status()
        time.sleep(POLITE_DELAY)
        return resp.text

    def _parse(self, xml_text: str) -> list[Paper]:
        """Parse arXiv Atom feed into Paper objects."""
        feed = feedparser.parse(xml_text)
        papers: list[Paper] = []

        for entry in feed.entries:
            try:
                papers.append(self._entry_to_paper(entry))
            except Exception as exc:
                logger.debug(f"Skipping malformed arXiv entry: {exc}")
        return papers

    @staticmethod
    def _entry_to_paper(entry) -> Paper:
        """Convert a single feedparser entry to a Paper."""
        # Extract arxiv_id from the entry id URL
        # e.g. "http://arxiv.org/abs/2301.12345v1" -> "2301.12345"
        raw_id = entry.get("id", "")
        arxiv_id = raw_id.split("/abs/")[-1]
        if "v" in arxiv_id:
            arxiv_id = arxiv_id[: arxiv_id.rfind("v")]

        # Authors
        authors = [a.get("name", "") for a in entry.get("authors", [])]

        # Year from published date
        published = entry.get("published", "")
        year = int(published[:4]) if len(published) >= 4 else None

        # DOI (sometimes in arxiv_doi field)
        doi = clean_doi(entry.get("arxiv_doi", None))

        # PDF link
        pdf_url = None
        for link in entry.get("links", []):
            if link.get("title") == "pdf" or link.get("type") == "application/pdf":
                pdf_url = link.get("href")
                break
        if not pdf_url and arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

        # Abstract: feedparser puts it in 'summary'
        abstract = entry.get("summary", "").strip()
        # Clean up newlines arXiv likes to insert
        abstract = " ".join(abstract.split())

        title = entry.get("title", "").strip()
        title = " ".join(title.split())

        return Paper(
            id=make_uuid(),
            source=PaperSource.ARXIV,
            source_id=arxiv_id,
            doi=doi,
            arxiv_id=arxiv_id,
            title=title,
            authors=authors,
            year=year,
            abstract=abstract,
            url_landing=f"https://arxiv.org/abs/{arxiv_id}",
            url_pdf=pdf_url,
            is_open_access=True,  # arXiv is always OA
            status=PaperStatus.DISCOVERED,
        )