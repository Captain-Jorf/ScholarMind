"""Service for grounded Persian explanation."""

from __future__ import annotations

import os

from loguru import logger

from scholarmind.analysis.context_builder import build_context
from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.persian.prompts import (
    PERSIAN_STYLE_GUIDANCE,
    PERSIAN_SYSTEM,
    PERSIAN_USER,
)
from scholarmind.persian.schemas import (
    PersianExplanationResponse,
    PersianExplanationStyle,
)
from scholarmind.retrieval.schemas import RetrievalChunk

PERSIAN_WEAK_CONTEXT_RESPONSE = (
    "اطلاعات موجود برای پاسخ‌دادن مطمئن به این سؤال کافی نیست."
)


class PersianExplanationService:
    """Generate grounded Persian explanations from retrieved chunks."""

    def __init__(self, llm: BaseLLMProvider) -> None:
        self.llm = llm

    def explain(
        self,
        question: str,
        chunks: list[RetrievalChunk],
        *,
        style: PersianExplanationStyle = "summary",
        max_context_chars: int = 6000,
        max_tokens: int = 800,
        temperature: float = 0.2,
        weak_threshold: float | None = None,
    ) -> PersianExplanationResponse:
        """Generate a grounded Persian explanation.

        Args:
            question: User question.
            chunks: Ranked retrieval chunks.
            style: Explanation style.
            max_context_chars: Soft character budget for context.
            max_tokens: LLM output token budget.
            temperature: LLM sampling temperature.
            weak_threshold: Minimum acceptable top-1 score.

        Returns:
            PersianExplanationResponse with explanation, citations, and weak flag.
        """
        threshold = _get_weak_threshold(weak_threshold)

        if not chunks:
            logger.warning(
                "No chunks provided for Persian explanation, returning weak-context response"
            )
            return PersianExplanationResponse(
                question=question,
                style=style,
                explanation=PERSIAN_WEAK_CONTEXT_RESPONSE,
                citations=[],
                weak_context=True,
            )

        top_score = chunks[0].score
        if top_score < threshold:
            logger.info(
                "Top similarity {:.3f} < threshold {:.3f} for Persian explanation",
                top_score,
                threshold,
            )
            return PersianExplanationResponse(
                question=question,
                style=style,
                explanation=PERSIAN_WEAK_CONTEXT_RESPONSE,
                citations=[],
                weak_context=True,
            )

        context_str, citations = build_context(chunks, max_chars=max_context_chars)
        style_guidance = PERSIAN_STYLE_GUIDANCE[style]
        user_prompt = PERSIAN_USER.format(
            style=style,
            style_guidance=style_guidance,
            context=context_str,
            question=question,
        )

        raw_explanation = self.llm.generate(
            system_prompt=PERSIAN_SYSTEM,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        return PersianExplanationResponse(
            question=question,
            style=style,
            explanation=raw_explanation.strip(),
            citations=citations,
            weak_context=False,
        )


def _get_weak_threshold(weak_threshold: float | None) -> float:
    """Resolve weak-context threshold from arg or environment."""
    if weak_threshold is not None:
        return weak_threshold
    # Persian queries against English chunks often have lower similarity
    # with multilingual models; default slightly lower than English QA (0.3)
    return float(os.getenv("WEAK_CONTEXT_THRESHOLD", "0.15"))