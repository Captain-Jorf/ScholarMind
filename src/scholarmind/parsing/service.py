"""High-level parsing service orchestrating backends and post-processing."""

from __future__ import annotations

from pathlib import Path

from loguru import logger

from scholarmind.parsing.backends import PdfplumberBackend, PypdfBackend
from scholarmind.parsing.backends.base import BaseParserBackend
from scholarmind.parsing.errors import EmptyPDFError, ParserBackendError, UnreadablePDFError
from scholarmind.parsing.layout import clean_pages
from scholarmind.parsing.references import extract_references
from scholarmind.parsing.schemas import ParsedPaper
from scholarmind.parsing.section_detector import detect_sections
from scholarmind.parsing.storage import save_parsed


class ParsingService:
    """Parse a PDF and produce a canonical ParsedPaper."""

    def __init__(self, backends: list[BaseParserBackend] | None = None):
        self._backends = backends or [PdfplumberBackend(), PypdfBackend()]

    def parse(self, paper_id: str, pdf_path: Path, persist: bool = True) -> ParsedPaper:
        """Parse the given PDF and (optionally) persist the JSON to disk."""
        if not pdf_path.exists():
            raise UnreadablePDFError(f"PDF not found: {pdf_path}")

        pages = []
        used_backend = ""
        last_error: Exception | None = None

        for backend in self._backends:
            try:
                pages = backend.extract_pages(pdf_path)
                used_backend = backend.backend_name
                break
            except ParserBackendError as exc:
                last_error = exc
                logger.info(f"backend '{backend.backend_name}' failed, trying next")

        if not pages:
            raise UnreadablePDFError(
                f"All backends failed for {pdf_path}: {last_error}"
            )

        cleaned = clean_pages(pages)
        full_text = "\n\n".join(p.text for p in cleaned).strip()
        if not full_text:
            raise EmptyPDFError(f"No extractable text in {pdf_path}")

        sections = detect_sections(cleaned)
        references = extract_references(sections)

        quality_flags: list[str] = []
        if not sections:
            quality_flags.append("no_sections_detected")
        if len(cleaned) < 3:
            quality_flags.append("very_short_paper")

        parsed = ParsedPaper(
            paper_id=paper_id,
            parser_backend=used_backend,
            num_pages=len(cleaned),
            full_text=full_text,
            pages=cleaned,
            sections=sections,
            references=references,
            quality_flags=quality_flags,
        )

        if persist:
            save_parsed(parsed)

        logger.info(
            f"parsed paper={paper_id} backend={used_backend} "
            f"pages={parsed.num_pages} sections={len(sections)}"
        )
        return parsed