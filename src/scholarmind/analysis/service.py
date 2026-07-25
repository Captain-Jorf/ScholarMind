"""High-level orchestrator for analysis operations.

Connects retrieval to QA / summarization through a single service.
"""

from __future__ import annotations

from loguru import logger

from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.analysis.qa import answer_question
from scholarmind.analysis.schemas import (
    GroundedAnswer,
    QARequest,
    QAResponse,
    SectionSummaryRequest,
    SummaryRequest,
    SummaryResponse,
)
from scholarmind.analysis.summarizer import summarize_paper, summarize_section
from scholarmind.retrieval.service import RetrievalService


class AnalysisService:
    """Orchestrates retrieval + LLM for QA and summarization."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
        llm: BaseLLMProvider,
    ) -> None:
        self._retrieval = retrieval_service
        self._llm = llm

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
        )

        return summarize_paper(chunks=chunks, llm=self._llm)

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
        )

        return summarize_section(
            section_name=request.section_name,
            chunks=chunks,
            llm=self._llm,
        )