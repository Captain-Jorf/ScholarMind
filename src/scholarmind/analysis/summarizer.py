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
    filtered = [
        c for c in chunks
        if c.section_name.lower().strip() == section_lower
    ]

    if not filtered:
        logger.info("No chunks found for section '{}'", section_name)
        return SummaryResponse(
            summary=f"No content found for section '{section_name}'.",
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