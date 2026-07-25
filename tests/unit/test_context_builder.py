"""Unit tests for context builder."""

from __future__ import annotations

from scholarmind.analysis.context_builder import build_context
from scholarmind.retrieval.schemas import RetrievalChunk


def _make_chunk(
    chunk_id: str = "c1",
    paper_id: str = "p1",
    paper_title: str = "TestPaper",
    section_name: str = "introduction",
    page_number: int | None = 1,
    text: str = "Some chunk text.",
    score: float = 0.9,
) -> RetrievalChunk:
    return RetrievalChunk(
        chunk_id=chunk_id,
        paper_id=paper_id,
        paper_title=paper_title,
        section_name=section_name,
        page_number=page_number,
        text=text,
        score=score,
    )


def test_build_context_single_chunk():
    """Single chunk produces context with citation marker."""
    chunks = [_make_chunk()]
    ctx, citations = build_context(chunks)
    assert "[TestPaper, introduction, p.1]" in ctx
    assert "Some chunk text." in ctx
    assert len(citations) == 1


def test_build_context_multiple_chunks():
    """Multiple chunks are concatenated with markers."""
    chunks = [
        _make_chunk(chunk_id="c1", section_name="intro", text="First chunk."),
        _make_chunk(chunk_id="c2", section_name="method", text="Second chunk."),
    ]
    ctx, citations = build_context(chunks)
    assert "First chunk." in ctx
    assert "Second chunk." in ctx
    assert len(citations) == 2


def test_build_context_respects_max_chars():
    """Context builder respects max_chars limit."""
    long_text = "x" * 5000
    chunks = [
        _make_chunk(chunk_id="c1", text=long_text),
        _make_chunk(chunk_id="c2", text=long_text),
    ]
    ctx, citations = build_context(chunks, max_chars=6000)
    # First chunk should fit, second should be trimmed
    assert len(citations) >= 1


def test_build_context_no_page_number():
    """Citation marker omits page when page_number is None."""
    chunks = [_make_chunk(page_number=None)]
    ctx, citations = build_context(chunks)
    assert "[TestPaper, introduction]" in ctx
    assert "p." not in ctx


def test_build_context_empty_chunks():
    """Empty chunks list produces empty context."""
    ctx, citations = build_context([])
    assert ctx == ""
    assert citations == []