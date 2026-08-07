"""High-level orchestrator for analysis operations.

Connects retrieval to QA / summarization / Persian explanation /
structured comparison / code generation through a single service.
"""

from __future__ import annotations

from loguru import logger

from scholarmind.analysis.compare import CompareService
from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.analysis.qa import answer_question
from scholarmind.analysis.schemas import (
    CompareRequest,
    CompareResponse,
    GroundedAnswer,
    QARequest,
    QAResponse,
    SectionSummaryRequest,
    SummaryRequest,
    SummaryResponse,
)
from scholarmind.analysis.summarizer import summarize_paper, summarize_section
from scholarmind.codegen.schemas import CodeGenRequest, CodeGenResponse
from scholarmind.codegen.service import CodeGenerationService
from scholarmind.persian.schemas import (
    PersianExplanationRequest,
    PersianExplanationResponse,
    PersianSummaryRequest,
    PersianSummaryResponse,
)
from scholarmind.persian.service import PersianExplanationService
from scholarmind.retrieval.service import RetrievalService


class AnalysisService:
    """Orchestrates retrieval + LLM for all analysis operations."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
        llm: BaseLLMProvider,
    ) -> None:
        self._retrieval = retrieval_service
        self._llm = llm
        self._persian = PersianExplanationService(llm)
        self._compare = CompareService(llm)
        self._codegen = CodeGenerationService(llm)

    def qa(self, request: QARequest) -> QAResponse:
        """Answer a grounded question.

        1. Retrieve top-k chunks via dense search.
        2. Build context with citation markers.
        3. Send to LLM.
        4. Return grounded answer with citations.
        """
        logger.info("QA request: '{}' (top_k={})", request.question[:80], request.top_k)

        chunks = self._retrieval.search_chunks(
            query=request.question,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
            mode=request.retrieval_mode,
        )

        grounded: GroundedAnswer = answer_question(
            question=request.question,
            chunks=chunks,
            llm=self._llm,
        )

        return QAResponse(
            question=request.question,
            answer=grounded.answer,
            citations=grounded.citations,
            weak_context=grounded.weak_context,
        )

    def summarize(self, request: SummaryRequest) -> SummaryResponse:
        """Generate a full-paper summary.

        Uses a broad query to retrieve representative chunks,
        then summarizes the collected context.
        """
        broad_query = "main contributions methods results conclusions"
        logger.info(
            "Summarize request (top_k={}, papers={})",
            request.top_k,
            request.paper_ids,
        )

        chunks = self._retrieval.search_chunks(
            query=broad_query,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
            mode=request.retrieval_mode,
        )

        return summarize_paper(chunks=chunks, llm=self._llm)

    def summarize_persian(self, request: PersianSummaryRequest) -> PersianSummaryResponse:
        """Generate a Persian summary without requiring a question.

        Uses broad query for retrieval, then Persian explanation.
        """
        broad_query = "main contributions methods results conclusions abstract"
        persian_question = "لطفاً این مقاله را به فارسی به صورت خلاصه و دقیق خلاصه کن"
        logger.info(
            "Persian summarize request (style={}, top_k={}, papers={})",
            request.style,
            request.top_k,
            request.paper_ids,
        )

        chunks = self._retrieval.search_chunks(
            query=broad_query,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
            mode=request.retrieval_mode,
        )

        resp = self._persian.explain(
            question=persian_question,
            chunks=chunks,
            style=request.style,
        )

        return PersianSummaryResponse(
            summary=resp.explanation,
            explanation=resp.explanation,
            citations=resp.citations,
            weak_context=resp.weak_context,
            style=resp.style,
        )

    def summarize_section(self, request: SectionSummaryRequest) -> SummaryResponse:
        """Generate a section-level summary.

        Retrieves chunks related to the section topic, then filters
        to only those matching the requested section name.
        """
        logger.info(
            "Section summarize: '{}' for paper '{}'",
            request.section_name,
            request.paper_id,
        )

        chunks = self._retrieval.search_chunks(
            query=request.section_name,
            top_k=request.top_k,
            paper_ids=[request.paper_id],
            mode=request.retrieval_mode,
        )

        return summarize_section(
            section_name=request.section_name,
            chunks=chunks,
            llm=self._llm,
        )

    def explain_persian(
        self,
        request: PersianExplanationRequest,
    ) -> PersianExplanationResponse:
        """Generate a grounded Persian explanation.

        1. Retrieve top-k chunks.
        2. Weak-context check.
        3. Build context and send Persian prompt to LLM.
        4. Return Persian explanation with citations.
        """
        logger.info(
            "Persian explanation: '{}' (style={}, top_k={})",
            request.question[:80],
            request.style,
            request.top_k,
        )

        chunks = self._retrieval.search_chunks(
            query=request.question,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
            mode=request.retrieval_mode,
        )

        return self._persian.explain(
            question=request.question,
            chunks=chunks,
            style=request.style,
        )

    def compare(self, request: CompareRequest) -> CompareResponse:
        """Compare two papers on specified aspects.

        1. Retrieve top-k chunks for each paper separately.
        2. Per-side weak-context check.
        3. Build paired context and send compare prompt to LLM.
        4. Parse structured JSON response.
        """
        logger.info(
            "Compare: paper_a='{}' vs paper_b='{}' aspects={} top_k={}",
            request.paper_id_a,
            request.paper_id_b,
            request.aspects,
            request.top_k,
        )

        aspect_query = " ".join(request.aspects)

        chunks_a = self._retrieval.search_chunks(
            query=aspect_query,
            top_k=request.top_k,
            paper_ids=[request.paper_id_a],
            mode=request.retrieval_mode,
        )

        chunks_b = self._retrieval.search_chunks(
            query=aspect_query,
            top_k=request.top_k,
            paper_ids=[request.paper_id_b],
            mode=request.retrieval_mode,
        )

        return self._compare.compare(
            paper_id_a=request.paper_id_a,
            paper_id_b=request.paper_id_b,
            chunks_a=chunks_a,
            chunks_b=chunks_b,
            aspects=request.aspects,
        )

    def generate_code(self, request: CodeGenRequest) -> CodeGenResponse:
        """Generate grounded Python code from paper methods.

        1. Retrieve top-k chunks (method sections preferred).
        2. Weak-context check.
        3. Build context and send codegen prompt to LLM.
        4. Return generated code with citations.
        """
        logger.info(
            "CodeGen: paper='{}' style={} top_k={}",
            request.paper_id,
            request.style,
            request.top_k,
        )

        method_query = "method algorithm implementation approach"

        chunks = self._retrieval.search_chunks(
            query=method_query,
            top_k=request.top_k,
            paper_ids=[request.paper_id],
            mode=request.retrieval_mode,
        )

        return self._codegen.generate(
            paper_id=request.paper_id,
            chunks=chunks,
            instruction=request.instruction,
            style=request.style,
        )