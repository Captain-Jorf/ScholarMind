"""Custom exceptions for the ingestion module."""


class IngestionError(Exception):
    """Base exception for ingestion operations."""


class DownloadError(IngestionError):
    """Raised when a PDF download fails."""


class InvalidPDFError(IngestionError):
    """Raised when an uploaded or downloaded file is not a valid PDF."""


class StorageError(IngestionError):
    """Raised when database operations fail."""