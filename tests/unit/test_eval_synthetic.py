"""Unit tests for synthetic QA generator."""

from __future__ import annotations

from scholarmind.evaluation.synthetic import generate_qa_pairs
from scholarmind.indexing.schemas import Chunk
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection


def _make_paper(paper_id: str = "paper-1") -> ParsedPaper:
    return ParsedPaper(
        paper_id=paper_id,
        parser_backend="fake",
        num_pages=6,
        full_text="dummy",
        pages=[],
        sections=[
            ParsedSection(
                section_id="s1",
                section_name="introduction",
                section_index=0,
                text="intro text",
                page_start=1,
                page_end=1,
            ),
            ParsedSection(
                section_id="s2",
                section_name="method",
                section_index=1,
                text="method text",
                page_start=2,
                page_end=3,
            ),
            ParsedSection(
                section_id="s3",
                section_name="results",
                section_index=2,
                text="results text",
                page_start=4,
                page_end=5,
            ),
        ],
        references=[],
    )


def _chunk(paper_id: str, section_name: str, chunk_id: str) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        paper_id=paper_id,
        section_name=section_name,
        section_index=0,
        page_number=1,
        text="some content",
    )


def test_generates_one_pair_per_section():
    paper = _make_paper()
    chunks = [
        _chunk("paper-1", "introduction", "c1"),
        _chunk("paper-1", "method", "c2"),
        _chunk("paper-1", "results", "c3"),
    ]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=10)
    assert len(pairs) == 3


def test_relevant_chunk_ids_match_section():
    paper = _make_paper()
    chunks = [
        _chunk("paper-1", "method", "c1"),
        _chunk("paper-1", "method", "c2"),
        _chunk("paper-1", "results", "c3"),
    ]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=10)
    method_pair = next(p for p in pairs if "method" in p.qa_id or "method" in p.question.lower())
    assert set(method_pair.relevant_chunk_ids) == {"c1", "c2"}


def test_respects_max_pairs():
    paper = _make_paper()
    chunks = [
        _chunk("paper-1", "introduction", "c1"),
        _chunk("paper-1", "method", "c2"),
        _chunk("paper-1", "results", "c3"),
    ]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=2)
    assert len(pairs) == 2


def test_max_pairs_zero():
    paper = _make_paper()
    chunks = [_chunk("paper-1", "introduction", "c1")]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=0)
    assert pairs == []


def test_skips_sections_without_chunks():
    paper = _make_paper()
    chunks = [_chunk("paper-1", "method", "c1")]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=10)
    assert len(pairs) == 1
    assert pairs[0].relevant_chunk_ids == ["c1"]


def test_ignores_chunks_from_other_papers():
    paper = _make_paper("paper-1")
    chunks = [
        _chunk("paper-1", "introduction", "c1"),
        _chunk("other-paper", "introduction", "c99"),
    ]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=10)
    intro_pair = next(p for p in pairs if p.relevant_chunk_ids)
    assert intro_pair.relevant_chunk_ids == ["c1"]


def test_source_is_synthetic():
    paper = _make_paper()
    chunks = [_chunk("paper-1", "introduction", "c1")]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=10)
    assert pairs[0].source == "synthetic"


def test_empty_paper_no_sections():
    paper = ParsedPaper(
        paper_id="empty",
        parser_backend="fake",
        num_pages=0,
        full_text="",
        pages=[],
        sections=[],
        references=[],
    )
    pairs = generate_qa_pairs(paper, [], max_pairs=5)
    assert pairs == []


def test_qa_ids_are_unique():
    paper = _make_paper()
    chunks = [
        _chunk("paper-1", "introduction", "c1"),
        _chunk("paper-1", "method", "c2"),
        _chunk("paper-1", "results", "c3"),
    ]
    pairs = generate_qa_pairs(paper, chunks, max_pairs=10)
    ids = [p.qa_id for p in pairs]
    assert len(ids) == len(set(ids))