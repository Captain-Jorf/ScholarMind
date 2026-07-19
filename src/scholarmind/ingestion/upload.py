"""Handling for user-uploaded PDF papers."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from loguru import logger

from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.ingestion.pdf_validator import validate_pdf_bytes, validate_pdf_file
from scholarmind.utils.ids import make_uuid
from scholarmind.utils.paths import get_raw_dir


class UploadService:
    """Persist uploaded PDFs and create matching Paper records."""

    def save(self, filename: str, content: bytes) -> Paper:
        """Validate + save an uploaded PDF and return a Paper record.

        The Paper title defaults to the original filename (without .pdf).
        Metadata can be enriched later by parsing.
        """
        validate_pdf_bytes(content, filename=filename)

        paper_id = make_uuid()
        target = get_raw_dir() / f"{paper_id}.pdf"
        target.write_bytes(content)

        try:
            validate_pdf_file(target)
        except Exception:
            target.unlink(missing_ok=True)
            raise

        clean_title = _derive_title(filename)
        logger.info(f"Uploaded '{filename}' as {paper_id}")

        return Paper(
            id=paper_id,
            source=PaperSource.UPLOAD,
            source_id=paper_id,
            title=clean_title,
            authors=[],
            abstract="",
            url_landing="",
            url_pdf=None,
            is_open_access=False,
            pdf_local_path=str(target),
            status=PaperStatus.UPLOADED,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )


def _derive_title(filename: str) -> str:
    """Derive a readable title from an uploaded filename."""
    name = Path(filename).stem
    name = name.replace("_", " ").replace("-", " ").strip()
    return name or "Untitled upload"