"""PDF parser backends."""

from scholarmind.parsing.backends.pdfplumber_backend import PdfplumberBackend
from scholarmind.parsing.backends.pypdf_backend import PypdfBackend

__all__ = [
    "PdfplumberBackend",
    "PypdfBackend",
]