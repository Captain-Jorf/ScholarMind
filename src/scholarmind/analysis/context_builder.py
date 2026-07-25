"""Build grounded context strings from retrieved chunks.

Packs retrieved chunks into a formatted prompt block with citation markers
so the LLM can reference [PaperTitle, section, p.N] in its answer.
"""

from __future__ import annotations

from scholarmind.retrieval.schemas import Citation, RetrievalChunk


def build_context(
    chunks: list[RetrievalChunk],
    max_chars: int = 6000,
) -> tuple[str, list[Citation]]:
    """Build a context string with citation markers from ranked chunks.

    Args:
        chunks: Ranked retrieval chunks (highest similarity first).
        max_chars: Soft character limit for the context block.

    Returns:
        Tuple of (formatted context string, list of Citation objects).
    """
    context_parts: list[str] = []
    citations: list[Citation] = []
    total_chars = 0

    for chunk in chunks:
        citation = _chunk_to_citation(chunk)
        marker = _format_marker(citation)
        block = f"{marker}\n{chunk.text}\n"

        if total_chars + len(block) > max_chars and context_parts:
            break

        context_parts.append(block)
        citations.append(citation)
        total_chars += len(block)

    context_str = "\n".join(context_parts).strip()
    return context_str, citations


def _chunk_to_citation(chunk: RetrievalChunk) -> Citation:
    """Convert a retrieval chunk to a citation object."""
    return Citation(
        chunk_id=chunk.chunk_id,
        paper_id=chunk.paper_id,
        paper_title=chunk.paper_title,
        section_name=chunk.section_name,
        page_number=chunk.page_number,
    )


def _format_marker(citation: Citation) -> str:
    """Format a citation marker for in-context display.

    Format: [PaperTitle, section, p.N]
    If page number is unknown: [PaperTitle, section]
    """
    if citation.page_number is not None:
        return f"[{citation.paper_title}, {citation.section_name}, p.{citation.page_number}]"
    return f"[{citation.paper_title}, {citation.section_name}]"