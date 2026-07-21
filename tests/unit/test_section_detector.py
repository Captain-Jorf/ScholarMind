"""Unit tests for section detection."""

from scholarmind.parsing.schemas import ParsedPage
from scholarmind.parsing.section_detector import detect_sections


def _pages(texts: list[str]) -> list[ParsedPage]:
    return [ParsedPage(page_number=i + 1, text=t) for i, t in enumerate(texts)]


def test_detects_standard_sections():
    pages = _pages(
        [
            "Abstract\nThis paper presents a study of transformers.\n\n"
            "Introduction\nBackground on the topic and motivation.",
            "Method\nWe propose a new architecture with attention.\n\n"
            "Experiments\nWe evaluate on standard benchmarks.",
            "Results\nOur model outperforms baselines.\n\n"
            "Conclusion\nWe demonstrated improvements.\n\n"
            "References\n[1] Foo et al., 2020.",
        ]
    )
    sections = detect_sections(pages)
    names = [s.section_name for s in sections]
    assert "abstract" in names
    assert "introduction" in names
    assert "method" in names
    assert "conclusion" in names

def test_handles_numbered_headings():
    pages = _pages(
        [
            "1. Introduction\nContent for intro.\n\n"
            "2. Method\nContent for method.\n\n"
            "3. Results\nContent for results.",
        ]
    )
    sections = detect_sections(pages)
    names = {s.section_name for s in sections}
    assert "introduction" in names
    assert "method" in names
    assert "results" in names


def test_returns_empty_when_no_headings():
    pages = _pages(["just prose without any section headings at all."])
    sections = detect_sections(pages)
    assert sections == []


def test_confidence_is_between_zero_and_one():
    pages = _pages(["Abstract\nBody.\n\nMethod\nMore body."])
    sections = detect_sections(pages)
    for s in sections:
        assert 0.0 <= s.confidence <= 1.0