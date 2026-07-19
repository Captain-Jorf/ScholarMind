"""Shared HTTP client utilities."""

import httpx

DEFAULT_TIMEOUT = 30.0
USER_AGENT = (
    "ScholarMind/0.1.0 "
    "(research-assistant; github.com/Captain-Jorf/scholarmind)"
)


def build_client(timeout: float = DEFAULT_TIMEOUT, **kwargs) -> httpx.Client:
    """Create a pre-configured httpx Client."""
    headers = {"User-Agent": USER_AGENT}
    headers.update(kwargs.pop("headers", {}))
    return httpx.Client(
        timeout=timeout,
        headers=headers,
        follow_redirects=True,
        **kwargs,
    )