"""Unit tests for parsed-paper on-disk storage."""

from scholarmind.parsing.schemas import ParsedPaper
from scholarmind.parsing.storage import delete_parsed, load_parsed, save_parsed


def _paper() -> ParsedPaper:
    return ParsedPaper(
        paper_id="paper-abc",
        parser_backend="pypdf",
        num_pages=1,
        full_text="hello world",
    )


def test_save_and_load_roundtrip():
    saved_path = save_parsed(_paper())
    assert saved_path.exists()
    loaded = load_parsed("paper-abc")
    assert loaded is not None
    assert loaded.paper_id == "paper-abc"
    assert loaded.full_text == "hello world"


def test_load_missing_returns_none():
    assert load_parsed("does-not-exist") is None


def test_delete_removes_file():
    save_parsed(_paper())
    assert delete_parsed("paper-abc") is True
    assert load_parsed("paper-abc") is None
    assert delete_parsed("paper-abc") is False