"""Unit tests for QA module."""

from __future__ import annotations

from scholarmind.analysis.llm_provider import FakeLLMProvider
from scholarmind.analysis.qa import WEAK_CONTEXT_RESPONSE, answer_question
from scholarmind.retrieval.schemas import RetrievalChunk


def _make_chunk(
    chunk_id: str = "c1",
    paper_id: str = "p1",
    paper_title: str = "TestPaper",
    section_name: str = "introduction",
    page_number: int = 1,
    text: str = "Neural networks learn representations.",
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


def test_qa_returns_grounded_answer():
    """QA returns a non-empty answer with citations."""
    chunks = [_make_chunk()]
    llm = FakeLLMProvider()
    result = answer_question("What is this about?", chunks, llm)
    assert result.answer
    assert len(result.citations) == 1
    assert result.weak_context is False


def test_qa_weak_context_no_chunks():
    """QA returns weak context when no chunks provided."""
    llm = FakeLLMProvider()
    result = answer_question("question", [], llm)
    assert result.weak_context is True
    assert result.answer == WEAK_CONTEXT_RESPONSE
    assert result.citations == []


def test_qa_weak_context_low_score():
    """QA returns weak context when top score is below threshold."""
    chunks = [_make_chunk(score=0.1)]
    llm = FakeLLMProvider()
    result = answer_question("question", chunks, llm, weak_threshold=0.3)
    assert result.weak_context is True
    assert result.answer == WEAK_CONTEXT_RESPONSE


def test_qa_multiple_chunks():
    """QA with multiple chunks includes multiple citations."""
    chunks = [
        _make_chunk(chunk_id="c1", section_name="intro", score=0.9),
        _make_chunk(chunk_id="c2", section_name="method", score=0.7),
    ]
    llm = FakeLLMProvider()
    result = answer_question("question", chunks, llm)
    assert len(result.citations) == 2
    assert result.weak_context is False


def test_qa_custom_threshold():
    """QA respects custom weak_threshold parameter."""
    chunks = [_make_chunk(score=0.25)]
    llm = FakeLLMProvider()

    # Below custom threshold
    result = answer_question("q", chunks, llm, weak_threshold=0.5)
    assert result.weak_context is True

    # Above custom threshold
    result = answer_question("q", chunks, llm, weak_threshold=0.2)
    assert result.weak_context is False