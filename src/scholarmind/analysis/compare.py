"""Structured comparison between two papers."""

from __future__ import annotations

import json
import os

from loguru import logger

from scholarmind.analysis.context_builder import build_context
from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.analysis.prompts import COMPARE_SYSTEM, COMPARE_USER
from scholarmind.analysis.schemas import (
    ComparedAspect,
    CompareResponse,
)
from scholarmind.retrieval.schemas import Citation, RetrievalChunk

COMPARE_WEAK_CONTEXT_RESPONSE = "Insufficient context for this aspect."


class CompareService:
    """Compare two papers on user-specified aspects."""

    def __init__(self, llm: BaseLLMProvider) -> None:
        self.llm = llm

    def compare(
        self,
        paper_id_a: str,
        paper_id_b: str,
        chunks_a: list[RetrievalChunk],
        chunks_b: list[RetrievalChunk],
        aspects: list[str],
        *,
        max_context_chars: int = 3000,
        max_tokens: int = 1200,
        temperature: float = 0.2,
        weak_threshold: float | None = None,
    ) -> CompareResponse:
        """Compare two papers on given aspects.

        Args:
            paper_id_a: ID of the first paper.
            paper_id_b: ID of the second paper.
            chunks_a: Retrieved chunks for paper A.
            chunks_b: Retrieved chunks for paper B.
            aspects: List of aspect names to compare.
            max_context_chars: Per-side context char budget.
            max_tokens: LLM output token budget.
            temperature: LLM sampling temperature.
            weak_threshold: Minimum acceptable top-1 score per side.

        Returns:
            CompareResponse with per-aspect structured comparison.
        """
        threshold = _get_weak_threshold(weak_threshold)
        weak_a = _is_weak(chunks_a, threshold)
        weak_b = _is_weak(chunks_b, threshold)

        if weak_a and weak_b:
            logger.warning("Both sides below weak-context threshold for compare")
            return _build_all_weak_response(
                paper_id_a, paper_id_b, aspects, weak_a=True, weak_b=True,
            )

        context_a, citations_a = build_context(chunks_a, max_chars=max_context_chars)
        context_b, citations_b = build_context(chunks_b, max_chars=max_context_chars)

        aspects_str = ", ".join(aspects)
        user_prompt = COMPARE_USER.format(
            aspects=aspects_str,
            paper_id_a=paper_id_a,
            paper_id_b=paper_id_b,
            context_a=context_a,
            context_b=context_b,
        )

        raw = self.llm.generate(
            system_prompt=COMPARE_SYSTEM,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        compared_aspects = _parse_compare_response(
            raw, aspects, citations_a, citations_b, weak_a, weak_b,
        )

        return CompareResponse(
            paper_id_a=paper_id_a,
            paper_id_b=paper_id_b,
            aspects=compared_aspects,
        )


def _get_weak_threshold(weak_threshold: float | None) -> float:
    """Resolve weak-context threshold from arg or environment."""
    if weak_threshold is not None:
        return weak_threshold
    return float(os.getenv("WEAK_CONTEXT_THRESHOLD", "0.3"))


def _is_weak(chunks: list[RetrievalChunk], threshold: float) -> bool:
    """Return True if chunks are empty or top score is below threshold."""
    if not chunks:
        return True
    return chunks[0].score < threshold


def _build_all_weak_response(
    paper_id_a: str,
    paper_id_b: str,
    aspects: list[str],
    *,
    weak_a: bool,
    weak_b: bool,
) -> CompareResponse:
    """Build a response where all aspects report insufficient context."""
    compared = [
        ComparedAspect(
            aspect=asp,
            summary_a=COMPARE_WEAK_CONTEXT_RESPONSE if weak_a else "",
            summary_b=COMPARE_WEAK_CONTEXT_RESPONSE if weak_b else "",
            differences="",
            citations_a=[],
            citations_b=[],
            weak_a=weak_a,
            weak_b=weak_b,
        )
        for asp in aspects
    ]
    return CompareResponse(
        paper_id_a=paper_id_a,
        paper_id_b=paper_id_b,
        aspects=compared,
    )


def _parse_compare_response(
    raw: str,
    aspects: list[str],
    citations_a: list[Citation],
    citations_b: list[Citation],
    weak_a: bool,
    weak_b: bool,
) -> list[ComparedAspect]:
    """Try to parse LLM JSON response into ComparedAspect list.

    If JSON parsing fails, fall back to one aspect with the raw text.
    """
    try:
        data = json.loads(raw)
        parsed_aspects = data.get("aspects", [])
        if not isinstance(parsed_aspects, list) or not parsed_aspects:
            raise ValueError("Empty or invalid aspects list")

        result: list[ComparedAspect] = []
        for item in parsed_aspects:
            result.append(
                ComparedAspect(
                    aspect=str(item.get("aspect", "unknown")),
                    summary_a=str(item.get("summary_a", "")),
                    summary_b=str(item.get("summary_b", "")),
                    differences=str(item.get("differences", "")),
                    citations_a=citations_a,
                    citations_b=citations_b,
                    weak_a=weak_a,
                    weak_b=weak_b,
                )
            )
        return result

    except (json.JSONDecodeError, ValueError, KeyError, TypeError):
        logger.warning("Failed to parse compare LLM response as JSON, using raw fallback")
        return [
            ComparedAspect(
                aspect=aspects[0] if aspects else "general",
                summary_a=raw if not weak_a else COMPARE_WEAK_CONTEXT_RESPONSE,
                summary_b="" if not weak_b else COMPARE_WEAK_CONTEXT_RESPONSE,
                differences=raw,
                citations_a=citations_a,
                citations_b=citations_b,
                weak_a=weak_a,
                weak_b=weak_b,
            )
        ]