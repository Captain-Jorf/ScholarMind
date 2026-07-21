"""Unit tests for the section-aware chunker."""

import pytest

from scholarmind.indexing.chunker import SectionAwareChunker
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection


def test_chunker_produces_chunks_per_section(sample_parsed_paper):
    chunks = SectionAwareChunker(chunk_size=80, overlap=10).chunk(sample_parsed_paper)
    assert chunks, "expected non-empty chunks"
    sections = {c.section_name for c in chunks}
    assert "introduction" in sections
    assert "method" in sections


def test_short_section_yields_single_chunk():
    paper = ParsedPaper(
        paper_id="short",
        parser_backend="pypdf",
        num_pages=1,
        full_text="only a few words here",
        sections=[
            ParsedSection(
                section_id="a",
                section_name="abstract",
                section_index=0,
                text="only a few words here",
                page_start=1,
                page_end=1,
            )
        ],
    )
    chunks = SectionAwareChunker(chunk_size=800).chunk(paper)
    assert len(chunks) == 1


def test_fallback_when_no_sections():
    paper = ParsedPaper(
        paper_id="nofsec",
        parser_backend="pypdf",
        num_pages=1,
        full_text=" ".join(["word"] * 500),
    )
    chunks = SectionAwareChunker(chunk_size=100, overlap=10).chunk(paper)
    assert len(chunks) > 1
    assert all(c.section_name == "unknown" for c in chunks)


def test_invalid_params_raise():
    with pytest.raises(ValueError):
        SectionAwareChunker(chunk_size=0)
    with pytest.raises(ValueError):
        SectionAwareChunker(chunk_size=100, overlap=100)