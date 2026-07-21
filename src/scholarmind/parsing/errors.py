"""Custom exceptions for the parsing module."""


class ParsingError(Exception):
    """Base exception for parsing operations."""


class UnreadablePDFError(ParsingError):
    """Raised when a PDF cannot be opened by any backend."""


class EmptyPDFError(ParsingError):
    """Raised when a PDF has no extractable text."""


class ParserBackendError(ParsingError):
    """Raised when a specific backend fails."""

    def __init__(self, backend: str, message: str):
        self.backend = backend
        super().__init__(f"[{backend}] {message}")