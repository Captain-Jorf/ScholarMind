"""Service for grounded code generation from paper methods."""

from __future__ import annotations

import os

from loguru import logger

from scholarmind.analysis.context_builder import build_context
from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.codegen.prompts import (
    CODEGEN_STYLE_GUIDANCE,
    CODEGEN_SYSTEM,
    CODEGEN_USER,
)
from scholarmind.codegen.schemas import (
    CodeGenResponse,
    CodeGenStyle,
)
from scholarmind.retrieval.schemas import RetrievalChunk

CODEGEN_WEAK_CONTEXT_RESPONSE = (
    "# Insufficient context to generate code.\n"
    "# The retrieved chunks do not contain enough method detail."
)

METHOD_SECTIONS = frozenset({
    "method",
    "methods",
    "methodology",
    "approach",
    "algorithm",
    "proposed method",
    "model",
    "architecture",
    "implementation",
})


class CodeGenerationService:
    """Generate grounded Python code from paper method descriptions."""

    def __init__(self, llm: BaseLLMProvider) -> None:
        self.llm = llm

    def generate(
        self,
        paper_id: str,
        chunks: list[RetrievalChunk],
        *,
        instruction: str | None = None,
        style: CodeGenStyle = "skeleton",
        max_context_chars: int = 6000,
        max_tokens: int = 1200,
        temperature: float = 0.1,
        weak_threshold: float | None = None,
        filter_method_sections: bool = True,
    ) -> CodeGenResponse:
        """Generate grounded Python code from retrieved chunks.

        Args:
            paper_id: Target paper ID.
            chunks: Retrieved chunks (pre-ranked).
            instruction: Optional user instruction to guide generation.
            style: Output style (skeleton, runnable, pseudocode).
            max_context_chars: Soft character budget for context.
            max_tokens: LLM output token budget.
            temperature: LLM sampling temperature.
            weak_threshold: Minimum acceptable top-1 score.
            filter_method_sections: If True, prefer method-related chunks.

        Returns:
            CodeGenResponse with generated code, citations, and weak flag.
        """
        threshold = _get_weak_threshold(weak_threshold)

        if filter_method_sections:
            chunks = _filter_method_chunks(chunks)

        if not chunks:
            logger.warning("No method chunks for code generation, returning weak response")
            return CodeGenResponse(
                paper_id=paper_id,
                style=style,
                language="python",
                code=CODEGEN_WEAK_CONTEXT_RESPONSE,
                citations=[],
                weak_context=True,
            )

        top_score = chunks[0].score
        if top_score < threshold:
            logger.info(
                "Top similarity {:.3f} < threshold {:.3f} for code generation",
                top_score,
                threshold,
            )
            return CodeGenResponse(
                paper_id=paper_id,
                style=style,
                language="python",
                code=CODEGEN_WEAK_CONTEXT_RESPONSE,
                citations=[],
                weak_context=True,
            )

        context_str, citations = build_context(chunks, max_chars=max_context_chars)
        style_guidance = CODEGEN_STYLE_GUIDANCE[style]
        instruction_text = instruction or "Generate code for the method described in the context."

        user_prompt = CODEGEN_USER.format(
            style=style,
            style_guidance=style_guidance,
            instruction=instruction_text,
            context=context_str,
        )

        raw_code = self.llm.generate(
            system_prompt=CODEGEN_SYSTEM,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        return CodeGenResponse(
            paper_id=paper_id,
            style=style,
            language="python",
            code=raw_code.strip(),
            citations=citations,
            weak_context=False,
        )


def _get_weak_threshold(weak_threshold: float | None) -> float:
    """Resolve weak-context threshold from arg or environment."""
    if weak_threshold is not None:
        return weak_threshold
    return float(os.getenv("WEAK_CONTEXT_THRESHOLD", "0.3"))


def _filter_method_chunks(chunks: list[RetrievalChunk]) -> list[RetrievalChunk]:
    """Filter chunks to prefer method-related sections.

    If filtering produces no results, returns the original list
    so we still have context to work with.
    """
    method_chunks = [
        c for c in chunks
        if c.section_name and c.section_name.lower().strip() in METHOD_SECTIONS
    ]
    if method_chunks:
        return method_chunks
    return chunks