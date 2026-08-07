"""Summarization with citation grounding.

Supports full-paper and section-level summarization.
"""

from __future__ import annotations

import os

from loguru import logger

from scholarmind.analysis.context_builder import build_context
from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.analysis.prompts import (
    SUMMARIZE_SECTION_SYSTEM,
    SUMMARIZE_SECTION_USER,
    SUMMARIZE_SYSTEM,
    SUMMARIZE_USER,
)
from scholarmind.analysis.schemas import SummaryResponse
from scholarmind.retrieval.schemas import RetrievalChunk

WEAK_CONTEXT_RESPONSE = (
    "The available context is not sufficient to generate "
    "a meaningful summary with confidence."
)


def summarize_paper(
    chunks: list[RetrievalChunk],
    llm: BaseLLMProvider,
    *,
    max_context_chars: int = 8000,
    max_tokens: int = 800,
    temperature: float = 0.2,
    weak_threshold: float | None = None,
) -> SummaryResponse:
    """Generate a grounded summary from retrieved chunks.

    Args:
        chunks: Ranked retrieval chunks.
        llm: LLM provider instance.
        max_context_chars: Soft limit for context block.
        max_tokens: Max output tokens.
        temperature: LLM sampling temperature.
        weak_threshold: Minimum similarity for top-1 chunk.

    Returns:
        SummaryResponse with text, citations, and weak_context flag.
    """
    if weak_threshold is None:
        weak_threshold = float(os.getenv("WEAK_CONTEXT_THRESHOLD", "0.3"))

    if not chunks:
        logger.warning("No chunks for summarization, returning weak-context response")
        return SummaryResponse(
            summary=WEAK_CONTEXT_RESPONSE,
            citations=[],
            weak_context=True,
        )

    top_score = chunks[0].score
    if top_score < weak_threshold:
        logger.info(
            "Top similarity {:.3f} < threshold {:.3f} for summarization",
            top_score,
            weak_threshold,
        )
        return SummaryResponse(
            summary=WEAK_CONTEXT_RESPONSE,
            citations=[],
            weak_context=True,
        )

    context_str, citations = build_context(chunks, max_chars=max_context_chars)

    user_prompt = SUMMARIZE_USER.format(context=context_str)

    logger.debug("Sending summarize prompt to LLM ({} chars context)", len(context_str))
    raw_summary = llm.generate(
        system_prompt=SUMMARIZE_SYSTEM,
        user_prompt=user_prompt,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    return SummaryResponse(
        summary=raw_summary.strip(),
        citations=citations,
        weak_context=False,
    )


def summarize_section(
    section_name: str,
    chunks: list[RetrievalChunk],
    llm: BaseLLMProvider,
    *,
    max_context_chars: int = 6000,
    max_tokens: int = 800,
    temperature: float = 0.2,
    weak_threshold: float | None = None,
) -> SummaryResponse:
    """Generate a grounded summary for a specific section.

    Filters chunks to only those matching the section name,
    then generates a focused summary.

    Args:
        section_name: Target section name.
        chunks: Ranked retrieval chunks (may contain mixed sections).
        llm: LLM provider instance.
        max_context_chars: Soft limit for context block.
        max_tokens: Max output tokens.
        temperature: LLM sampling temperature.
        weak_threshold: Minimum similarity for top-1 chunk.

    Returns:
        SummaryResponse with section-focused text and citations.
    """
    if weak_threshold is None:
        weak_threshold = float(os.getenv("WEAK_CONTEXT_THRESHOLD", "0.3"))

    section_lower = section_name.lower().strip()
    # Alias map for common section variations
    SECTION_ALIASES = {
        "method": {"method", "methods", "methodology", "approach", "model", "architecture", "proposed method"},
        "introduction": {"introduction", "intro"},
        "related_work": {"related work", "related works", "prior work", "background"},
        "experiments": {"experiments", "experimental setup", "evaluation", "setup"},
        "results": {"results", "findings", "experimental results"},
        "conclusion": {"conclusion", "conclusions", "concluding remarks"},
        "abstract": {"abstract"},
        "discussion": {"discussion"},
    }
    # Build allowed set for requested section
    allowed_names = {section_lower}
    for canonical, aliases in SECTION_ALIASES.items():
        if section_lower == canonical or section_lower in aliases:
            allowed_names = allowed_names.union(aliases)
            allowed_names.add(canonical)
        elif canonical in section_lower or section_lower in canonical:
            allowed_names.add(canonical)

    filtered = []
    for c in chunks:
        c_name = c.section_name.lower().strip()
        # exact match, alias match, or substring match
        if c_name == section_lower or c_name in allowed_names or section_lower in c_name or c_name in section_lower:
            filtered.append(c)

    if not filtered:
        # Fallback: if paper has no detected sections (e.g., all chunks are "unknown"),
        # use all chunks rather than returning empty. This improves UX for short PDFs
        # and papers where section detector failed.
        has_only_unknown = all(c.section_name.lower().strip() == "unknown" for c in chunks)
        if has_only_unknown and chunks:
            logger.info(
                "No matching section '{}' but all chunks are unknown, falling back to all chunks",
                section_name,
            )
            filtered = list(chunks)
        else:
            logger.info("No chunks found for section '{}'", section_name)
            return SummaryResponse(
                summary=f"No content found for section '{section_name}'. Available sections: {', '.join(sorted(set(c.section_name for c in chunks)))}",
                citations=[],
                weak_context=True,
            )

    top_score = filtered[0].score
    if top_score < weak_threshold:
        logger.info(
            "Top similarity {:.3f} < threshold {:.3f} for section '{}'",
            top_score,
            weak_threshold,
            section_name,
        )
        return SummaryResponse(
            summary=WEAK_CONTEXT_RESPONSE,
            citations=[],
            weak_context=True,
        )

    context_str, citations = build_context(filtered, max_chars=max_context_chars)

    user_prompt = SUMMARIZE_SECTION_USER.format(
        context=context_str,
        section_name=section_name,
    )

    logger.debug(
        "Sending section-summarize prompt for '{}' ({} chars)",
        section_name,
        len(context_str),
    )
    raw_summary = llm.generate(
        system_prompt=SUMMARIZE_SECTION_SYSTEM,
        user_prompt=user_prompt,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    return SummaryResponse(
        summary=raw_summary.strip(),
        citations=citations,
        weak_context=False,
    )