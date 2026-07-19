"""Paper source connectors."""

from scholarmind.discovery.connectors.arxiv import ArxivConnector
from scholarmind.discovery.connectors.openalex import OpenAlexConnector
from scholarmind.discovery.connectors.semantic_scholar import SemanticScholarConnector

__all__ = [
    "ArxivConnector",
    "OpenAlexConnector",
    "SemanticScholarConnector",
]