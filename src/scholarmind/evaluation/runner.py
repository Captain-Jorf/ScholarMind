"""Evaluation runner orchestrating retrieval and metric aggregation."""

from __future__ import annotations

from scholarmind.evaluation.metrics import (
    citation_coverage,
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from scholarmind.evaluation.schemas import (
    EvalReport,
    EvalResult,
    QAPair,
    RetrievalEvalScores,
)
from scholarmind.retrieval.schemas import RetrievalMode
from scholarmind.retrieval.service import RetrievalService


class EvaluationRunner:
    """Run retrieval evaluation over a QA dataset."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
        analysis_service=None,
    ) -> None:
        self._retrieval = retrieval_service
        self._analysis = analysis_service

    def run(
        self,
        qa_pairs: list[QAPair],
        mode: RetrievalMode = RetrievalMode.DENSE,
        top_k: int = 5,
        run_qa: bool = False,
    ) -> EvalReport:
        """
        Run evaluation over a list of QA pairs.

        Args:
            qa_pairs: dataset to evaluate.
            mode: retrieval mode (dense or hybrid).
            top_k: number of chunks to retrieve per query.
            run_qa: if True and analysis_service is set, also run QA
                    and compute citation_coverage and weak_context_rate.
        """
        per_query: list[EvalResult] = []

        for pair in qa_pairs:
            result = self._evaluate_one(pair, mode=mode, top_k=top_k, run_qa=run_qa)
            per_query.append(result)

        return self._aggregate(per_query, mode=mode, top_k=top_k)

    def _evaluate_one(
        self,
        pair: QAPair,
        mode: RetrievalMode,
        top_k: int,
        run_qa: bool,
    ) -> EvalResult:
        chunks = self._retrieval.search_chunks(
            query=pair.question,
            top_k=top_k,
            paper_ids=[pair.paper_id],
            mode=mode,
        )
        retrieved_ids = [c.chunk_id for c in chunks]

        scores = RetrievalEvalScores(
            precision_at_k=precision_at_k(retrieved_ids, pair.relevant_chunk_ids, top_k),
            recall_at_k=recall_at_k(retrieved_ids, pair.relevant_chunk_ids, top_k),
            mrr=mrr(retrieved_ids, pair.relevant_chunk_ids),
            ndcg_at_k=ndcg_at_k(retrieved_ids, pair.relevant_chunk_ids, top_k),
        )

        coverage = 0.0
        weak = False
        answer_text: str | None = None

        if run_qa and self._analysis is not None:
            answer_text, coverage, weak = self._run_qa(pair, retrieved_ids)

        return EvalResult(
            qa_id=pair.qa_id,
            question=pair.question,
            mode=mode,
            top_k=top_k,
            retrieved_chunk_ids=retrieved_ids,
            relevant_chunk_ids=list(pair.relevant_chunk_ids),
            retrieval_scores=scores,
            citation_coverage=coverage,
            weak_context=weak,
            answer=answer_text,
        )

    def _run_qa(
        self,
        pair: QAPair,
        retrieved_ids: list[str],
    ) -> tuple[str | None, float, bool]:
        """Run QA and return (answer, citation_coverage, weak_context)."""
        from scholarmind.analysis.schemas import QARequest

        try:
            response = self._analysis.qa(
                QARequest(
                    question=pair.question,
                    top_k=len(retrieved_ids) or 5,
                    paper_ids=[pair.paper_id],
                )
            )
        except Exception:
            return None, 0.0, False

        # response is QAResponse with answer:str, citations:list[Citation], weak_context:bool
        try:
            citation_ids = [c.chunk_id for c in getattr(response, "citations", [])]
            coverage = citation_coverage(citation_ids, retrieved_ids)
            weak = bool(getattr(response, "weak_context", False))
            answer_text = getattr(response, "answer", None)
            return answer_text, coverage, weak
        except Exception:
            # Fallback if response shape unexpected
            return getattr(response, "answer", None), 0.0, bool(
                getattr(response, "weak_context", False)
            )

    def _aggregate(
        self,
        results: list[EvalResult],
        mode: RetrievalMode,
        top_k: int,
    ) -> EvalReport:
        n = len(results)
        if n == 0:
            return EvalReport(
                mode=mode,
                top_k=top_k,
                num_queries=0,
                mean_precision_at_k=0.0,
                mean_recall_at_k=0.0,
                mean_mrr=0.0,
                mean_ndcg_at_k=0.0,
                mean_citation_coverage=0.0,
                weak_context_rate=0.0,
                per_query_results=[],
            )

        mean_p = sum(r.retrieval_scores.precision_at_k for r in results) / n
        mean_r = sum(r.retrieval_scores.recall_at_k for r in results) / n
        mean_mrr = sum(r.retrieval_scores.mrr for r in results) / n
        mean_ndcg = sum(r.retrieval_scores.ndcg_at_k for r in results) / n
        mean_cov = sum(r.citation_coverage for r in results) / n
        weak_rate = sum(1 for r in results if r.weak_context) / n

        return EvalReport(
            mode=mode,
            top_k=top_k,
            num_queries=n,
            mean_precision_at_k=mean_p,
            mean_recall_at_k=mean_r,
            mean_mrr=mean_mrr,
            mean_ndcg_at_k=mean_ndcg,
            mean_citation_coverage=mean_cov,
            weak_context_rate=weak_rate,
            per_query_results=results,
        )