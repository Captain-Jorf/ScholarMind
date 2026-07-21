"""Unit tests for reference extraction."""

from scholarmind.parsing.references import extract_references
from scholarmind.parsing.schemas import ParsedSection


def _refs_section(text: str) -> list[ParsedSection]:
    return [
        ParsedSection(
            section_id="r",
            section_name="references",
            section_index=0,
            text=text,
            page_start=10,
            page_end=11,
        )
    ]


def test_extracts_numbered_references():
    text = (
        "[1] Author A. Title one. Journal, 2020.\n"
        "[2] Author B. Title two. Conference, 2021.\n"
        "[3] Author C. Title three. Workshop, 2019."
    )
    refs = extract_references(_refs_section(text))
    assert len(refs) >= 3
    years = {r.year for r in refs}
    assert 2020 in years


def test_no_references_section_returns_empty():
    other = [
        ParsedSection(
            section_id="x",
            section_name="method",
            section_index=0,
            text="method body",
            page_start=1,
            page_end=1,
        )
    ]
    assert extract_references(other) == []