"""Unit tests for text utilities."""

from scholarmind.utils.text import clean_doi, normalize_title, truncate


def test_normalize_title_lowercases_and_strips_punctuation():
    assert normalize_title("Attention Is All You Need!") == "attention is all you need"


def test_normalize_title_collapses_whitespace():
    assert normalize_title("  BERT:   Pre-training   Deep") == "bert pretraining deep"


def test_normalize_title_handles_accents():
    assert normalize_title("Éléphant") == "elephant"


def test_clean_doi_strips_url_prefix():
    assert clean_doi("https://doi.org/10.1000/xyz") == "10.1000/xyz"


def test_clean_doi_returns_none_for_empty():
    assert clean_doi("") is None
    assert clean_doi(None) is None


def test_truncate_short_text_unchanged():
    assert truncate("hello", 20) == "hello"


def test_truncate_long_text_gets_ellipsis():
    result = truncate("a" * 100, 10)
    assert result.endswith("...")
    assert len(result) == 10