"""Unit tests for the PDF validator."""

import pytest

from scholarmind.ingestion.errors import InvalidPDFError
from scholarmind.ingestion.pdf_validator import validate_pdf_bytes, validate_pdf_file


def test_validate_pdf_bytes_accepts_valid_pdf(minimal_pdf_bytes):
    validate_pdf_bytes(minimal_pdf_bytes, filename="ok.pdf")


def test_validate_pdf_bytes_rejects_empty():
    with pytest.raises(InvalidPDFError):
        validate_pdf_bytes(b"", filename="empty.pdf")


def test_validate_pdf_bytes_rejects_bad_header():
    with pytest.raises(InvalidPDFError):
        validate_pdf_bytes(b"not a pdf at all", filename="fake.pdf")


def test_validate_pdf_file_reads_pages(tmp_path, minimal_pdf_bytes):
    path = tmp_path / "sample.pdf"
    path.write_bytes(minimal_pdf_bytes)
    pages = validate_pdf_file(path)
    assert pages >= 1


def test_validate_pdf_file_missing(tmp_path):
    with pytest.raises(InvalidPDFError):
        validate_pdf_file(tmp_path / "missing.pdf")