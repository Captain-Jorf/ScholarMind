"""Unit tests for the deduplicator."""

from scholarmind.discovery.deduplicator import deduplicate_papers
from scholarmind.discovery.schemas import Paper, PaperSource


def _make(source: PaperSource, title: str, doi=None, arxiv_id=None, year=2023, cites=0):
    return Paper(
        source=source,
        source_id="x",
        title=title,
        doi=doi,
        arxiv_id=arxiv_id,
        year=year,
        citation_count=cites,
    )


def test_dedup_by_doi_merges_metadata():
    a = _make(PaperSource.ARXIV, "Paper A", doi="10.1/xyz", arxiv_id="1234.5678")
    b = _make(PaperSource.OPENALEX, "Paper A", doi="10.1/xyz", cites=42)
    result = deduplicate_papers([a, b])
    assert len(result) == 1
    merged = result[0]
    assert merged.source == PaperSource.OPENALEX
    assert merged.arxiv_id == "1234.5678"
    assert merged.citation_count == 42


def test_dedup_by_arxiv_id():
    a = _make(PaperSource.ARXIV, "Paper B", arxiv_id="2101.00001")
    b = _make(PaperSource.SEMANTIC_SCHOLAR, "Paper B", arxiv_id="2101.00001")
    result = deduplicate_papers([a, b])
    assert len(result) == 1


def test_dedup_by_title_and_year():
    a = _make(PaperSource.ARXIV, "Attention Is All You Need", year=2017)
    b = _make(
        PaperSource.SEMANTIC_SCHOLAR,
        "Attention is all you need!",
        year=2017,
    )
    result = deduplicate_papers([a, b])
    assert len(result) == 1


def test_no_dedup_for_different_titles():
    a = _make(PaperSource.ARXIV, "Paper A", year=2020)
    b = _make(PaperSource.ARXIV, "Paper B", year=2020)
    result = deduplicate_papers([a, b])
    assert len(result) == 2


def test_dedup_empty_input():
    assert deduplicate_papers([]) == []