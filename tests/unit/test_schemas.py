"""Unit tests for discovery schemas."""

from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus


def test_paper_defaults():
    p = Paper(source=PaperSource.ARXIV, title="Test")
    assert p.status == PaperStatus.DISCOVERED
    assert p.authors == []
    assert p.is_open_access is False
    assert len(p.id) == 36


def test_paper_serialization_roundtrip():
    p = Paper(source=PaperSource.OPENALEX, title="Roundtrip")
    dumped = p.model_dump()
    restored = Paper(**dumped)
    assert restored.id == p.id
    assert restored.source == PaperSource.OPENALEX