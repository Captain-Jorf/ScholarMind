"""Section-aware chunking for parsed papers."""

from __future__ import annotations

import re

from scholarmind.indexing.schemas import Chunk
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection

DEFAULT_CHUNK_SIZE = 800
DEFAULT_OVERLAP = 100
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


class SectionAwareChunker:
    """Split a parsed paper into chunks that respect section boundaries."""

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_OVERLAP,
    ):
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if overlap < 0 or overlap >= chunk_size:
            raise ValueError("overlap must be non-negative and smaller than chunk_size")
        self._chunk_size = chunk_size
        self._overlap = overlap

    def chunk(self, paper: ParsedPaper) -> list[Chunk]:
        """Return a list of chunks for the entire paper."""
        if paper.sections:
            chunks: list[Chunk] = []
            for section in paper.sections:
                chunks.extend(self._chunk_section(paper.paper_id, section))
            return chunks
        return self._chunk_fallback(paper)

    def _chunk_section(self, paper_id: str, section: ParsedSection) -> list[Chunk]:
        tokens = section.text.split()
        if not tokens:
            return []

        pieces: list[list[str]] = []
        if len(tokens) <= self._chunk_size:
            pieces.append(tokens)
        else:
            step = self._chunk_size - self._overlap
            for start in range(0, len(tokens), step):
                window = tokens[start : start + self._chunk_size]
                if not window:
                    break
                pieces.append(window)
                if start + self._chunk_size >= len(tokens):
                    break

        chunks: list[Chunk] = []
        for idx, piece in enumerate(pieces):
            text = _rejoin(piece)
            chunks.append(
                Chunk(
                    paper_id=paper_id,
                    section_name=section.section_name,
                    section_index=section.section_index,
                    page_number=section.page_start,
                    position=idx,
                    text=text,
                    token_count=len(piece),
                )
            )
        return chunks

    def _chunk_fallback(self, paper: ParsedPaper) -> list[Chunk]:
        """Fallback chunker when no sections were detected."""
        tokens = paper.full_text.split()
        if not tokens:
            return []
        step = self._chunk_size - self._overlap
        chunks: list[Chunk] = []
        position = 0
        for start in range(0, len(tokens), step):
            window = tokens[start : start + self._chunk_size]
            if not window:
                break
            chunks.append(
                Chunk(
                    paper_id=paper.paper_id,
                    section_name="unknown",
                    section_index=0,
                    page_number=1,
                    position=position,
                    text=_rejoin(window),
                    token_count=len(window),
                )
            )
            position += 1
            if start + self._chunk_size >= len(tokens):
                break
        return chunks


def _rejoin(tokens: list[str]) -> str:
    return " ".join(tokens).strip()