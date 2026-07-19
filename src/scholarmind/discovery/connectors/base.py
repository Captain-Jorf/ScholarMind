"""Abstract base class for paper source connectors."""

from __future__ import annotations

from abc import ABC, abstractmethod

from scholarmind.discovery.schemas import Paper


class BaseConnector(ABC):
    """Interface that every source connector must implement."""

    @abstractmethod
    def search(self, query: str, limit: int = 20) -> list[Paper]:
        """Search the source for papers matching *query*.

        Must return a list of Paper objects in the unified schema.
        Should never raise on transient errors; log and return [].
        """

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Human-readable name of this source."""