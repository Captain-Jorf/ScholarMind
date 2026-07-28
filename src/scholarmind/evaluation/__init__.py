"""Evaluation package for retrieval and answer quality."""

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

__all__ = [
    "EvalReport",
    "EvalResult",
    "QAPair",
    "RetrievalEvalScores",
    "citation_coverage",
    "mrr",
    "ndcg_at_k",
    "precision_at_k",
    "recall_at_k",
]