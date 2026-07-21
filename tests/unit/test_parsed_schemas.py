"""Unit tests for parsing schemas."""

from scholarmind.parsing.schemas import ParsedPage, ParsedPaper, ParsedSection


def test_parsed_paper_defaults():
    p = ParsedPaper(
        paper_id="x",
        parser_backend="pypdf",
        num_pages=1,
        full_text="hello",
    )
    assert p.parser_version
    assert p.sections == []
    assert p.pages == []
    assert p.quality_flags == []


def test_parsed_section_roundtrip():
    s = ParsedSection(
        section_id="a",
        section_name="method",
        section_index=0,
        text="body",
        page_start=1,
        page_end=1,
    )
    dumped = s.model_dump()
    restored = ParsedSection(**dumped)
    assert restored.section_name == "method"


def test_parsed_page_basic():
    page = ParsedPage(page_number=1, text="hi")
    assert page.page_number == 1
    assert page.text == "hi"