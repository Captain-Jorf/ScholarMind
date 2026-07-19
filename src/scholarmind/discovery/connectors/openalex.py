"""OpenAlex API connector for paper discovery."""

from __future__ import annotations

from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from scholarmind.config import get_settings
from scholarmind.discovery.connectors.base import BaseConnector
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.utils.http import build_client
from scholarmind.utils.ids import make_uuid
from scholarmind.utils.text import clean_doi

OPENALEX_API_URL = "https://api.openalex.org/works"


class OpenAlexConnector(BaseConnector):
    """Connector for the OpenAlex REST API."""

    @property
    def source_name(self) -> str:
        return "openalex"

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        """Search OpenAlex for papers matching the query."""
        try:
            data = self._fetch(query, limit)
            papers = self._parse(data)
            logger.info(f"OpenAlex returned {len(papers)} papers for '{query}'")
            return papers
        except Exception as exc:
            logger.warning(f"OpenAlex search failed: {exc}")
            return []

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, OSError)),
        reraise=True,
    )
    def _fetch(self, query: str, limit: int) -> dict:
        """Fetch JSON from the OpenAlex API."""
        params: dict = {
            "search": query,
            "per_page": min(limit, 50),
            "sort": "relevance_score:desc",
        }
        email = get_settings().openalex_email
        if email:
            params["mailto"] = email

        with build_client(timeout=30.0) as client:
            resp = client.get(OPENALEX_API_URL, params=params)
            resp.raise_for_status()
        return resp.json()

    def _parse(self, data: dict) -> list[Paper]:
        """Parse OpenAlex JSON response into Paper objects."""
        results = data.get("results", [])
        papers: list[Paper] = []
        for item in results:
            try:
                papers.append(self._item_to_paper(item))
            except Exception as exc:
                logger.debug(f"Skipping malformed OpenAlex item: {exc}")
        return papers

    @staticmethod
    def _item_to_paper(item: dict) -> Paper:
        """Convert a single OpenAlex work to a Paper."""
        openalex_id = item.get("id", "")
        raw_doi = item.get("doi")
        doi = clean_doi(raw_doi)

        # Extract arXiv ID from alternate IDs if available
        ids = item.get("ids", {})
        arxiv_id: str | None = None
        if "arxiv.org" in str(ids):
            for val in ids.values():
                if "arxiv" in str(val).lower():
                    arxiv_id = str(val).split("/")[-1]
                    break

        # Authors
        authorships = item.get("authorships", [])
        authors = []
        for a in authorships:
            name = a.get("author", {}).get("display_name", "")
            if name:
                authors.append(name)

        # Abstract from inverted index
        abstract = _reconstruct_abstract(item.get("abstract_inverted_index"))

        # Open access
        oa = item.get("open_access", {})
        is_oa = oa.get("is_oa", False)
        oa_url = oa.get("oa_url")

        # Venue
        location = item.get("primary_location") or {}
        source_info = location.get("source") or {}
        venue = source_info.get("display_name")

        # Landing page
        landing = item.get("primary_location", {}).get("landing_page_url", "")
        if not landing and raw_doi:
            landing = f"https://doi.org/{doi}"

        return Paper(
            id=make_uuid(),
            source=PaperSource.OPENALEX,
            source_id=openalex_id,
            doi=doi,
            arxiv_id=arxiv_id,
            title=item.get("title", "Untitled"),
            authors=authors,
            year=item.get("publication_year"),
            venue=venue,
            abstract=abstract,
            citation_count=item.get("cited_by_count"),
            url_landing=landing or "",
            url_pdf=oa_url,
            is_open_access=is_oa,
            status=PaperStatus.DISCOVERED,
        )


def _reconstruct_abstract(inverted_index: dict | None) -> str:
    """Reconstruct full abstract from OpenAlex inverted index format."""
    if not inverted_index:
        return ""
    word_positions: dict[int, str] = {}
    for word, positions in inverted_index.items():
        for pos in positions:
            word_positions[pos] = word
    if not word_positions:
        return ""
    max_pos = max(word_positions.keys())
    return " ".join(word_positions.get(i, "") for i in range(max_pos + 1)).strip()