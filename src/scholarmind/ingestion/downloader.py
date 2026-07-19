"""PDF downloader for open-access papers."""

from __future__ import annotations

from pathlib import Path

from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from scholarmind.discovery.schemas import Paper
from scholarmind.ingestion.errors import DownloadError
from scholarmind.ingestion.pdf_validator import validate_pdf_bytes
from scholarmind.utils.http import build_client
from scholarmind.utils.paths import get_raw_dir


class PDFDownloader:
    """Download PDFs for open-access papers into data/raw."""

    def download(self, paper: Paper) -> Path:
        """Download the paper's PDF and return the local file path.

        Raises DownloadError if the paper has no PDF URL or the download fails.
        """
        if not paper.url_pdf:
            raise DownloadError(
                f"Paper '{paper.title[:60]}' has no open-access PDF URL"
            )

        target = get_raw_dir() / f"{paper.id}.pdf"
        try:
            content = self._fetch(paper.url_pdf)
            validate_pdf_bytes(content, filename=target.name)
            target.write_bytes(content)
            logger.info(f"Downloaded {paper.title[:60]} -> {target}")
            return target
        except DownloadError:
            raise
        except Exception as exc:
            raise DownloadError(f"Failed to download {paper.url_pdf}: {exc}") from exc

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=15),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, OSError)),
        reraise=True,
    )
    def _fetch(self, url: str) -> bytes:
        """Fetch raw bytes from a URL."""
        with build_client(timeout=60.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.content