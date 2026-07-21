"""Shared pytest fixtures for ScholarMind."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Redirect every test's data_dir to a unique temp directory."""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("ARTIFACTS_DIR", str(tmp_path / "artifacts"))

    from scholarmind.config import get_settings

    get_settings.cache_clear()

    from scholarmind.ingestion.storage import db as db_module

    db_module.reset_engine_for_tests()

    from scholarmind.api.dependencies import (
        reset_dependencies_for_tests,
        use_fake_embedder,
    )

    reset_dependencies_for_tests()
    use_fake_embedder(True)

    yield data_dir

    get_settings.cache_clear()
    db_module.reset_engine_for_tests()
    reset_dependencies_for_tests()
    use_fake_embedder(False)


@pytest.fixture
def client() -> TestClient:
    """Provide a FastAPI TestClient with a fresh app instance."""
    from scholarmind.api.app import create_app

    return TestClient(create_app())


@pytest.fixture
def fixtures_dir() -> Path:
    """Return the path to the tests/fixtures directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def minimal_pdf_bytes() -> bytes:
    """Return the bytes of a minimal, valid one-page PDF."""
    return (
        b"%PDF-1.1\n"
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 300]"
        b"/Contents 4 0 R/Resources<<>>>>endobj\n"
        b"4 0 obj<</Length 44>>stream\n"
        b"BT /F1 12 Tf 50 250 Td (Hello ScholarMind) Tj ET\n"
        b"endstream endobj\n"
        b"xref\n0 5\n"
        b"0000000000 65535 f \n"
        b"0000000010 00000 n \n"
        b"0000000053 00000 n \n"
        b"0000000100 00000 n \n"
        b"0000000185 00000 n \n"
        b"trailer<</Size 5/Root 1 0 R>>\n"
        b"startxref\n260\n%%EOF\n"
    )


@pytest.fixture
def live_tests_enabled() -> bool:
    """Whether to run tests against real external APIs."""
    return os.environ.get("SCHOLARMIND_LIVE_TESTS") == "1"


@pytest.fixture
def sample_parsed_paper():
    """Return a small hand-crafted ParsedPaper for chunker/index tests."""
    from scholarmind.parsing.schemas import ParsedPaper, ParsedSection

    intro_text = " ".join(["intro-word"] * 200)
    method_text = " ".join(["method-word"] * 200)
    return ParsedPaper(
        paper_id="fake-paper-1",
        parser_backend="pypdf",
        num_pages=2,
        full_text=intro_text + "\n\n" + method_text,
        sections=[
            ParsedSection(
                section_id="s1",
                section_name="introduction",
                section_index=0,
                text=intro_text,
                page_start=1,
                page_end=1,
                confidence=0.9,
            ),
            ParsedSection(
                section_id="s2",
                section_name="method",
                section_index=1,
                text=method_text,
                page_start=2,
                page_end=2,
                confidence=0.9,
            ),
        ],
    )