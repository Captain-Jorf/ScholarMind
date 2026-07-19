"""Unit tests for the OA resolver."""

from scholarmind.discovery.oa_resolver import resolve_oa_url
from scholarmind.discovery.schemas import Paper, PaperSource


def test_resolve_keeps_existing_url():
    paper = Paper(
        source=PaperSource.OPENALEX,
        title="X",
        url_pdf="https://example.com/x.pdf",
        is_open_access=True,
    )
    result = resolve_oa_url(paper)
    assert result.url_pdf == "https://example.com/x.pdf"


def test_resolve_uses_arxiv_id_when_available():
    paper = Paper(
        source=PaperSource.OPENALEX,
        title="X",
        arxiv_id="2301.12345",
    )
    result = resolve_oa_url(paper)
    assert result.url_pdf == "https://arxiv.org/pdf/2301.12345.pdf"
    assert result.is_open_access is True


def test_resolve_returns_original_when_nothing_available():
    paper = Paper(
        source=PaperSource.OPENALEX,
        title="X",
    )
    result = resolve_oa_url(paper)
    assert result.url_pdf is None
    assert result.is_open_access is False