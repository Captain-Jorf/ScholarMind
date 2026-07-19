"""Integration tests for the /discovery endpoints (mocked connectors)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from scholarmind.api.app import create_app
from scholarmind.api.dependencies import get_discovery_service
from scholarmind.discovery.schemas import Paper, PaperSource
from scholarmind.discovery.service import DiscoveryService


class _StubConnector:
    def __init__(self, source: PaperSource, papers: list[Paper]):
        self._source = source
        self._papers = papers

    @property
    def source_name(self) -> str:
        return self._source.value

    def search(self, query: str, limit: int = 20) -> list[Paper]:
        return list(self._papers)


def _stub_service() -> DiscoveryService:
    arxiv_paper = Paper(
        source=PaperSource.ARXIV,
        source_id="a1",
        title="Shared Paper",
        arxiv_id="9999.0001",
        year=2024,
        is_open_access=True,
        url_pdf="https://arxiv.org/pdf/9999.0001.pdf",
    )
    openalex_paper = Paper(
        source=PaperSource.OPENALEX,
        source_id="o1",
        title="Shared Paper",
        arxiv_id="9999.0001",
        year=2024,
        citation_count=42,
        is_open_access=True,
        url_pdf="https://arxiv.org/pdf/9999.0001.pdf",
    )
    return DiscoveryService(
        connectors={
            PaperSource.ARXIV: _StubConnector(PaperSource.ARXIV, [arxiv_paper]),
            PaperSource.OPENALEX: _StubConnector(PaperSource.OPENALEX, [openalex_paper]),
        }
    )


def test_discovery_search_deduplicates_and_persists():
    app = create_app()
    app.dependency_overrides[get_discovery_service] = _stub_service
    client = TestClient(app)
    try:
        body = {
            "query": "transformers",
            "limit": 10,
            "sources": ["arxiv", "openalex"],
        }
        resp = client.post("/discovery/search", json=body)
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["total"] == 2
        assert payload["deduplicated_count"] == 1

        listing = client.get("/library/papers").json()
        assert len(listing) == 1
    finally:
        app.dependency_overrides.clear()


def test_download_missing_paper_returns_404(client):
    resp = client.post("/discovery/download", json={"paper_id": "nope"})
    assert resp.status_code == 404