"""Primary PDF backend based on pdfplumber."""

from __future__ import annotations

from pathlib import Path

import pdfplumber
from loguru import logger

from scholarmind.parsing.backends.base import BaseParserBackend
from scholarmind.parsing.errors import ParserBackendError
from scholarmind.parsing.schemas import ParsedPage


class PdfplumberBackend(BaseParserBackend):
    """PDF text extraction using pdfplumber."""

    @property
    def backend_name(self) -> str:
        return "pdfplumber"

    def extract_pages(self, pdf_path: Path) -> list[ParsedPage]:
        pages: list[ParsedPage] = []
        try:
            with pdfplumber.open(str(pdf_path)) as pdf:
                for idx, page in enumerate(pdf.pages, start=1):
                    text = page.extract_text() or ""
                    pages.append(ParsedPage(page_number=idx, text=text))
        except Exception as exc:
            logger.warning(f"pdfplumber failed on {pdf_path}: {exc}")
            raise ParserBackendError("pdfplumber", str(exc)) from exc

        if not any(p.text.strip() for p in pages):
            raise ParserBackendError(
                "pdfplumber",
                "extracted zero non-empty pages",
            )
        return pages