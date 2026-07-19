"""Lightweight PDF validation utilities."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from scholarmind.ingestion.errors import InvalidPDFError

PDF_MAGIC_BYTES = b"%PDF-"
MAX_UPLOAD_SIZE_MB = 50


def validate_pdf_bytes(content: bytes, filename: str = "upload.pdf") -> None:
    """Validate raw PDF bytes.

    Raises InvalidPDFError if invalid.
    """
    if not content:
        raise InvalidPDFError(f"{filename} is empty")

    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_UPLOAD_SIZE_MB:
        raise InvalidPDFError(
            f"{filename} is {size_mb:.1f} MB, exceeds "
            f"{MAX_UPLOAD_SIZE_MB} MB limit"
        )

    if not content.startswith(PDF_MAGIC_BYTES):
        raise InvalidPDFError(f"{filename} is not a valid PDF (bad header)")


def validate_pdf_file(path: Path) -> int:
    """Validate a PDF file on disk. Returns number of pages.

    Raises InvalidPDFError if invalid or unreadable.
    """
    if not path.exists():
        raise InvalidPDFError(f"File not found: {path}")

    try:
        reader = PdfReader(str(path))
        num_pages = len(reader.pages)
    except PdfReadError as exc:
        raise InvalidPDFError(f"Cannot parse PDF {path.name}: {exc}") from exc

    if num_pages == 0:
        raise InvalidPDFError(f"{path.name} has 0 pages")

    return num_pages