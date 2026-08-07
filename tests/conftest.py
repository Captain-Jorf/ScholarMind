"""Shared test fixtures and configuration."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scholarmind.analysis.llm_provider import use_fake_llm
from scholarmind.api.dependencies import reset_dependencies_for_tests, use_fake_embedder
from scholarmind.config import get_settings as get_app_settings
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection


@pytest.fixture(autouse=True)
def _isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Redirect DATA_DIR to a fresh tmp directory for every test."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    # Lower weak threshold for fake-embedder tests: random cosine can be negative
    # Use -1.0 so even negative similarities pass (cosine range [-1,1])
    monkeypatch.setenv("WEAK_CONTEXT_THRESHOLD", "-1.0")

    get_app_settings.cache_clear()
    reset_dependencies_for_tests()

    from scholarmind.ingestion.storage import db as _db_mod

    _db_mod.reset_engine_for_tests()

    use_fake_embedder(True)
    use_fake_llm(True)

    yield

    use_fake_embedder(False)
    use_fake_llm(False)
    reset_dependencies_for_tests()
    get_app_settings.cache_clear()
    _db_mod.reset_engine_for_tests()


@pytest.fixture
def client() -> TestClient:
    """Fresh test client with isolated app."""
    from scholarmind.api.app import app

    return TestClient(app)


@pytest.fixture
def fixtures_dir() -> Path:
    """Path to the tests/fixtures/ directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def minimal_pdf_bytes() -> bytes:
    """A valid one-page PDF for upload/parse tests (~500 bytes)."""
    return (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length 44 >>\nstream\nBT /F1 12 Tf 100 700 Td "
        b"(Hello World) Tj ET\nendstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
        b"\nendobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n"
        b"0000000058 00000 n \n0000000115 00000 n \n0000000266 00000 n \n"
        b"0000000360 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n441\n%%EOF\n"
    )


@pytest.fixture
def sample_parsed_paper() -> ParsedPaper:
    """A ParsedPaper with 2 sections for chunker/retrieval tests."""
    dummy_text = "This is a test sentence for the section content. " * 20
    return ParsedPaper(
        paper_id="test-paper-001",
        parser_backend="fake",
        num_pages=5,
        full_text=dummy_text * 2,
        pages=[],
        sections=[
            ParsedSection(
                section_id="sec-intro",
                section_name="introduction",
                section_index=0,
                text=dummy_text,
                page_start=1,
                page_end=2,
            ),
            ParsedSection(
                section_id="sec-method",
                section_name="method",
                section_index=1,
                text=dummy_text,
                page_start=3,
                page_end=5,
            ),
        ],
        references=[],
    )