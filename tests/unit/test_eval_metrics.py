"""Unit tests for evaluation metrics."""

from __future__ import annotations

import math

from scholarmind.evaluation.metrics import (
    citation_coverage,
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


class TestPrecisionAtK:
    def test_all_relevant(self):
        assert precision_at_k(["a", "b", "c"], ["a", "b", "c"], k=3) == 1.0

    def test_none_relevant(self):
        assert precision_at_k(["x", "y", "z"], ["a", "b"], k=3) == 0.0

    def test_partial_relevant(self):
        # 2 of top 3 are relevant
        assert precision_at_k(["a", "b", "z"], ["a", "b", "c"], k=3) == 2 / 3

    def test_top_k_smaller_than_retrieved(self):
        assert precision_at_k(["a", "b", "c", "d"], ["c", "d"], k=2) == 0.0

    def test_k_zero(self):
        assert precision_at_k(["a"], ["a"], k=0) == 0.0

    def test_empty_retrieved(self):
        assert precision_at_k([], ["a"], k=5) == 0.0


class TestRecallAtK:
    def test_all_relevant_found(self):
        assert recall_at_k(["a", "b", "c"], ["a", "b", "c"], k=3) == 1.0

    def test_partial_recall(self):
        # 2 out of 3 relevant items are in top-3
        assert recall_at_k(["a", "b", "x"], ["a", "b", "c"], k=3) == 2 / 3

    def test_zero_recall(self):
        assert recall_at_k(["x", "y"], ["a", "b"], k=2) == 0.0

    def test_empty_relevant(self):
        assert recall_at_k(["a"], [], k=5) == 0.0

    def test_recall_bounded_by_k(self):
        # Only k=1 top result checked, only 1 of 3 relevant found
        assert recall_at_k(["a", "b", "c"], ["a", "b", "c"], k=1) == 1 / 3


class TestMRR:
    def test_first_result_relevant(self):
        assert mrr(["a", "b", "c"], ["a"]) == 1.0

    def test_second_result_relevant(self):
        assert mrr(["x", "a", "b"], ["a"]) == 0.5

    def test_third_result_relevant(self):
        assert mrr(["x", "y", "a"], ["a"]) == 1 / 3

    def test_no_relevant_found(self):
        assert mrr(["x", "y", "z"], ["a"]) == 0.0

    def test_empty_relevant(self):
        assert mrr(["a", "b"], []) == 0.0

    def test_multiple_relevant_uses_first(self):
        # b appears at rank 2, so MRR = 1/2
        assert mrr(["x", "b", "a"], ["a", "b"]) == 0.5


class TestNDCGAtK:
    def test_perfect_ranking(self):
        assert ndcg_at_k(["a", "b", "c"], ["a", "b", "c"], k=3) == 1.0

    def test_reverse_ranking_still_perfect_binary(self):
        # All relevant items in top-k, order changes DCG but IDCG matches
        result = ndcg_at_k(["c", "b", "a"], ["a", "b", "c"], k=3)
        assert result == 1.0

    def test_partial_ranking(self):
        # One relevant at rank 1
        result = ndcg_at_k(["a", "x", "y"], ["a", "b"], k=3)
        # DCG = 1/log2(2) = 1
        # IDCG = 1/log2(2) + 1/log2(3) = 1 + 0.6309...
        expected = 1.0 / (1.0 + 1.0 / math.log2(3))
        assert math.isclose(result, expected, abs_tol=1e-6)

    def test_no_relevant_in_topk(self):
        assert ndcg_at_k(["x", "y", "z"], ["a"], k=3) == 0.0

    def test_empty_relevant(self):
        assert ndcg_at_k(["a", "b"], [], k=3) == 0.0

    def test_k_zero(self):
        assert ndcg_at_k(["a"], ["a"], k=0) == 0.0


class TestCitationCoverage:
    def test_all_citations_in_retrieved(self):
        assert citation_coverage(["c1", "c2"], ["c1", "c2", "c3"]) == 1.0

    def test_partial_coverage(self):
        assert citation_coverage(["c1", "c2", "c4"], ["c1", "c2", "c3"]) == 2 / 3

    def test_no_citations(self):
        assert citation_coverage([], ["c1", "c2"]) == 0.0

    def test_all_hallucinated(self):
        assert citation_coverage(["c9", "c8"], ["c1", "c2"]) == 0.0