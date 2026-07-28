"""Schemas for the evaluation framework."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from scholarmind.retrieval.schemas import RetrievalMode


class QAPair(BaseModel):
    """A single evaluation question with ground-truth relevance labels."""

    model_config = ConfigDict(extra="ignore")

    qa_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    paper_id: str = Field(..., min_length=1)
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    reference_answer: str | None = None
    source: str = Field(default="manual")  # manual | synthetic


class RetrievalEvalScores(BaseModel):
    """Per-query retrieval metrics."""

    model_config = ConfigDict(extra="ignore")

    precision_at_k: float = 0.0
    recall_at_k: float = 0.0
    mrr: float = 0.0
    ndcg_at_k: float = 0.0


class EvalResult(BaseModel):
    """Evaluation result for a single QA pair."""

    model_config = ConfigDict(extra="ignore")

    qa_id: str
    question: str
    mode: RetrievalMode
    top_k: int
    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    retrieval_scores: RetrievalEvalScores = Field(default_factory=RetrievalEvalScores)
    citation_coverage: float = 0.0
    weak_context: bool = False
    answer: str | None = None


class EvalReport(BaseModel):
    """Aggregated evaluation report over a QA dataset."""

    model_config = ConfigDict(extra="ignore")

    created_at: datetime = Field(default_factory=datetime.utcnow)
    mode: RetrievalMode
    top_k: int
    num_queries: int
    mean_precision_at_k: float
    mean_recall_at_k: float
    mean_mrr: float
    mean_ndcg_at_k: float
    mean_citation_coverage: float
    weak_context_rate: float
    per_query_results: list[EvalResult] = Field(default_factory=list)