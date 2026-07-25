"""Unit tests for summarizer module."""

from __future__ import annotations

from scholarmind.analysis.llm_provider import FakeLLMProvider
from scholarmind.analysis.summarizer import (
    WEAK_CONTEXT_RESPONSE,
    summarize_paper,
    summarize_section,
)
from scholarmind.retrieval.schemas import RetrievalChunk


def _make_chunk(
    chunk_id: str = "c1",
    paper_id: str = "p1",
    paper_title: str = "TestPaper",
    section_name: str = "introduction",
    page_number: int = 1,
    text: str = "We propose a new method for text classification.",
    score: float = 0.8,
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


# --- summarize_paper ---

def test_summarize_paper_returns_summary():
    """Paper summarization returns non-empty summary with citations."""
    chunks = [_make_chunk()]
    llm = FakeLLMProvider()
    result = summarize_paper(chunks, llm)
    assert result.summary
    assert len(result.citations) == 1
    assert result.weak_context is False


def test_summarize_paper_weak_no_chunks():
    """Paper summarization returns weak context when no chunks."""
    llm = FakeLLMProvider()
    result = summarize_paper([], llm)
    assert result.weak_context is True
    assert result.summary == WEAK_CONTEXT_RESPONSE


def test_summarize_paper_weak_low_score():
    """Paper summarization returns weak context when score below threshold."""
    chunks = [_make_chunk(score=0.1)]
    llm = FakeLLMProvider()
    result = summarize_paper(chunks, llm, weak_threshold=0.3)
    assert result.weak_context is True


# --- summarize_section ---

def test_summarize_section_returns_summary():
    """Section summarization returns focused summary."""
    chunks = [
        _make_chunk(chunk_id="c1", section_name="method", score=0.9),
        _make_chunk(chunk_id="c2", section_name="results", score=0.8),
    ]
    llm = FakeLLMProvider()
    result = summarize_section("method", chunks, llm)
    assert result.summary
    assert result.weak_context is False
    # Only method section should be in citations
    assert all(c.section_name == "method" for c in result.citations)


def test_summarize_section_no_matching_section():
    """Section summarization with no matching chunks returns weak context."""
    chunks = [_make_chunk(section_name="introduction")]
    llm = FakeLLMProvider()
    result = summarize_section("conclusion", chunks, llm)
    assert result.weak_context is True
    assert "conclusion" in result.summary.lower()


def test_summarize_section_weak_low_score():
    """Section summarization returns weak context for low score."""
    chunks = [_make_chunk(section_name="method", score=0.1)]
    llm = FakeLLMProvider()
    result = summarize_section("method", chunks, llm, weak_threshold=0.3)
    assert result.weak_context is True