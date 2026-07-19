"""Custom exceptions for the discovery module."""


class DiscoveryError(Exception):
    """Base exception for discovery operations."""


class ConnectorError(DiscoveryError):
    """Raised when a source connector fails."""

    def __init__(self, source: str, message: str):
        self.source = source
        super().__init__(f"[{source}] {message}")


class RateLimitError(ConnectorError):
    """Raised when a source API rate-limits us."""


class NoResultsError(DiscoveryError):
    """Raised when a search returns no results from any source."""