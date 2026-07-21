"""Unit tests for layout cleanup."""

from scholarmind.parsing.layout import clean_pages
from scholarmind.parsing.schemas import ParsedPage


def _pages(texts: list[str]) -> list[ParsedPage]:
    return [ParsedPage(page_number=i + 1, text=t) for i, t in enumerate(texts)]


def test_drops_repeating_headers():
    pages = _pages(
        [
            "ScholarMind Journal\nActual content one",
            "ScholarMind Journal\nActual content two",
            "ScholarMind Journal\nActual content three",
        ]
    )
    cleaned = clean_pages(pages)
    for page in cleaned:
        assert "ScholarMind Journal" not in page.text


def test_fixes_hyphenation():
    pages = _pages(["hyper-\nparameter tuning matters."])
    cleaned = clean_pages(pages)
    assert "hyperparameter" in cleaned[0].text


def test_collapses_whitespace():
    pages = _pages(["word     word\n\n\n\nmore"])
    cleaned = clean_pages(pages)
    assert "word word" in cleaned[0].text
    assert "\n\n\n" not in cleaned[0].text


def test_empty_input_returns_empty():
    assert clean_pages([]) == []