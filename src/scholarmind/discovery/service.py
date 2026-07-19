"""High-level discovery service orchestrating connectors, dedup, and OA."""

from __future__ import annotations

from loguru import logger

from scholarmind.discovery.connectors import (
    ArxivConnector,
    OpenAlexConnector,
    SemanticScholarConnector,
)
from scholarmind.discovery.connectors.base import BaseConnector
from scholarmind.discovery.deduplicator import deduplicate_papers
from scholarmind.discovery.normalizer import normalize_papers
from scholarmind.discovery.oa_resolver import resolve_papers
from scholarmind.discovery.schemas import Paper, PaperSource

_DEFAULT_CONNECTORS: dict[PaperSource, type[BaseConnector]] = {
    PaperSource.ARXIV: ArxivConnector,
    PaperSource.OPENALEX: OpenAlexConnector,
    PaperSource.SEMANTIC_SCHOLAR: SemanticScholarConnector,
}


class DiscoveryService:
    """Orchestrates multi-source paper discovery."""

    def __init__(
        self,
        connectors: dict[PaperSource, BaseConnector] | None = None,
    ):
        if connectors is None:
            connectors = {
                source: cls() for source, cls in _DEFAULT_CONNECTORS.items()
            }
        self._connectors = connectors

    def search(
        self,
        query: str,
        limit: int = 20,
        sources: list[PaperSource] | None = None,
    ) -> tuple[list[Paper], int]:
        """Search across selected sources, dedup, and resolve OA URLs.

        Returns (papers, raw_total_before_dedup).
        """
        if sources is None:
            sources = list(self._connectors.keys())

        all_papers: list[Paper] = []
        for source in sources:
            connector = self._connectors.get(source)
            if connector is None:
                logger.warning(f"No connector registered for source: {source}")
                continue
            all_papers.extend(connector.search(query, limit=limit))

        raw_total = len(all_papers)
        all_papers = normalize_papers(all_papers)
        all_papers = deduplicate_papers(all_papers)
        all_papers = resolve_papers(all_papers)

        # Rank: OA first, then by citation_count desc, then by year desc
        all_papers.sort(
            key=lambda p: (
                p.is_open_access,
                p.citation_count or 0,
                p.year or 0,
            ),
            reverse=True,
        )

        return all_papers[:limit], raw_total