"""Unit tests for EvaluationRunner."""

from __future__ import annotations

from scholarmind.evaluation.runner import EvaluationRunner
from scholarmind.evaluation.schemas import QAPair
from scholarmind.retrieval.schemas import RetrievalChunk, RetrievalMode


def _make_chunk(chunk_id: str, paper_id: str = "paper-1") -> RetrievalChunk:
    return RetrievalChunk(
        chunk_id=chunk_id,
        paper_id=paper_id,
        paper_title="Test Paper",
        section_name="introduction",
        page_number=1,
        text=f"text for {chunk_id}",
        score=0.9,
    )


class FakeRetrievalService:
    """Fake retrieval service returning canned chunk lists per query."""

    def __init__(self, results_map: dict[str, list[RetrievalChunk]]):
        self._results = results_map
        self.calls: list[dict] = []

    def search_chunks(self, query, top_k=5, paper_ids=None, mode=RetrievalMode.DENSE):
        self.calls.append(
            {"query": query, "top_k": top_k, "paper_ids": paper_ids, "mode": mode}
        )
        return self._results.get(query, [])[:top_k]


def _pair(qa_id: str, question: str, relevant: list[str]) -> QAPair:
    return QAPair(
        qa_id=qa_id,
        question=question,
        paper_id="paper-1",
        relevant_chunk_ids=relevant,
    )


def test_runner_returns_report_with_correct_num_queries():
    service = FakeRetrievalService(
        {
            "q1": [_make_chunk("c1")],
            "q2": [_make_chunk("c2")],
        }
    )
    runner = EvaluationRunner(retrieval_service=service)
    pairs = [_pair("qa1", "q1", ["c1"]), _pair("qa2", "q2", ["c2"])]

    report = runner.run(pairs, mode=RetrievalMode.DENSE, top_k=5)

    assert report.num_queries == 2
    assert len(report.per_query_results) == 2


def test_runner_computes_perfect_metrics():
    service = FakeRetrievalService(
        {"q1": [_make_chunk("c1"), _make_chunk("c2")]}
    )
    runner = EvaluationRunner(retrieval_service=service)
    pairs = [_pair("qa1", "q1", ["c1", "c2"])]

    report = runner.run(pairs, top_k=2)

    assert report.mean_recall_at_k == 1.0
    assert report.mean_mrr == 1.0
    assert report.mean_ndcg_at_k == 1.0


def test_runner_computes_zero_metrics_on_miss():
    service = FakeRetrievalService(
        {"q1": [_make_chunk("x1"), _make_chunk("x2")]}
    )
    runner = EvaluationRunner(retrieval_service=service)
    pairs = [_pair("qa1", "q1", ["c1"])]

    report = runner.run(pairs, top_k=2)

    assert report.mean_precision_at_k == 0.0
    assert report.mean_recall_at_k == 0.0
    assert report.mean_mrr == 0.0


def test_runner_passes_mode_and_paper_ids():
    service = FakeRetrievalService({"q1": [_make_chunk("c1")]})
    runner = EvaluationRunner(retrieval_service=service)
    pairs = [_pair("qa1", "q1", ["c1"])]

    runner.run(pairs, mode=RetrievalMode.HYBRID, top_k=3)

    call = service.calls[0]
    assert call["mode"] == RetrievalMode.HYBRID
    assert call["top_k"] == 3
    assert call["paper_ids"] == ["paper-1"]


def test_runner_empty_dataset():
    service = FakeRetrievalService({})
    runner = EvaluationRunner(retrieval_service=service)

    report = runner.run([], top_k=5)

    assert report.num_queries == 0
    assert report.mean_precision_at_k == 0.0
    assert report.per_query_results == []


def test_runner_no_qa_when_analysis_missing():
    service = FakeRetrievalService({"q1": [_make_chunk("c1")]})
    runner = EvaluationRunner(retrieval_service=service, analysis_service=None)
    pairs = [_pair("qa1", "q1", ["c1"])]

    report = runner.run(pairs, top_k=5, run_qa=True)

    # No analysis service means citation_coverage stays 0 and weak_context False
    assert report.mean_citation_coverage == 0.0
    assert report.weak_context_rate == 0.0


def test_runner_hybrid_mode_report():
    service = FakeRetrievalService({"q1": [_make_chunk("c1")]})
    runner = EvaluationRunner(retrieval_service=service)
    pairs = [_pair("qa1", "q1", ["c1"])]

    report = runner.run(pairs, mode=RetrievalMode.HYBRID, top_k=5)

    assert report.mode == RetrievalMode.HYBRID