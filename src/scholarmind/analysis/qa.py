"""Grounded question answering over retrieved chunks.

Supports single-paper and multi-paper QA with citation grounding.
"""

from __future__ import annotations

import os

from loguru import logger

from scholarmind.analysis.context_builder import build_context
from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.analysis.prompts import QA_SYSTEM, QA_USER
from scholarmind.analysis.schemas import GroundedAnswer
from scholarmind.retrieval.schemas import RetrievalChunk

WEAK_CONTEXT_RESPONSE = (
    "The available context is not sufficient to answer "
    "this question with confidence."
)


def answer_question(
    question: str,
    chunks: list[RetrievalChunk],
    llm: BaseLLMProvider,
    *,
    max_context_chars: int = 6000,
    max_tokens: int = 800,
    temperature: float = 0.2,
    weak_threshold: float | None = None,
) -> GroundedAnswer:
    """Generate a grounded answer from retrieved chunks.

    Args:
        question: User question.
        chunks: Ranked retrieval chunks (highest similarity first).
        llm: LLM provider instance.
        max_context_chars: Soft limit for context block.
        max_tokens: Max output tokens for LLM.
        temperature: LLM sampling temperature.
        weak_threshold: Minimum similarity for top-1 chunk.
            If None, reads from WEAK_CONTEXT_THRESHOLD env (default 0.3).

    Returns:
        GroundedAnswer with text, citations, and weak_context flag.
    """
    if weak_threshold is None:
        weak_threshold = float(os.getenv("WEAK_CONTEXT_THRESHOLD", "0.3"))

    if not chunks:
        logger.warning("No chunks provided for QA, returning weak-context response")
        return GroundedAnswer(
            answer=WEAK_CONTEXT_RESPONSE,
            citations=[],
            weak_context=True,
        )

    top_score = chunks[0].score
    if top_score < weak_threshold:
        logger.info(
            "Top similarity {:.3f} < threshold {:.3f}, returning weak-context response",
            top_score,
            weak_threshold,
        )
        return GroundedAnswer(
            answer=WEAK_CONTEXT_RESPONSE,
            citations=[],
            weak_context=True,
        )

    context_str, citations = build_context(chunks, max_chars=max_context_chars)

    user_prompt = QA_USER.format(context=context_str, question=question)

    logger.debug("Sending QA prompt to LLM ({} chars context)", len(context_str))
    raw_answer = llm.generate(
        system_prompt=QA_SYSTEM,
        user_prompt=user_prompt,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    return GroundedAnswer(
        answer=raw_answer.strip(),
        citations=citations,
        weak_context=False,
    )