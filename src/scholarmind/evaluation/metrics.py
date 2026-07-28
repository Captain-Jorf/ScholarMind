"""Retrieval and answer-quality metrics for evaluation."""

from __future__ import annotations

import math
from collections.abc import Iterable


def precision_at_k(retrieved: Iterable[str], relevant: Iterable[str], k: int) -> float:
    """
    Fraction of top-k retrieved items that are relevant.

    P@k = |retrieved[:k] ∩ relevant| / k
    """
    if k <= 0:
        return 0.0

    retrieved_list = list(retrieved)[:k]
    if not retrieved_list:
        return 0.0

    relevant_set = set(relevant)
    hits = sum(1 for r in retrieved_list if r in relevant_set)
    return hits / k


def recall_at_k(retrieved: Iterable[str], relevant: Iterable[str], k: int) -> float:
    """
    Fraction of relevant items found in the top-k.

    R@k = |retrieved[:k] ∩ relevant| / |relevant|
    """
    relevant_set = set(relevant)
    if not relevant_set:
        return 0.0

    retrieved_list = list(retrieved)[:k]
    hits = sum(1 for r in retrieved_list if r in relevant_set)
    return hits / len(relevant_set)


def mrr(retrieved: Iterable[str], relevant: Iterable[str]) -> float:
    """
    Mean Reciprocal Rank for a single query.

    Returns 1/rank of the first relevant item, or 0 if none found.
    """
    relevant_set = set(relevant)
    if not relevant_set:
        return 0.0

    for rank, item in enumerate(retrieved, start=1):
        if item in relevant_set:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved: Iterable[str], relevant: Iterable[str], k: int) -> float:
    """
    Normalized Discounted Cumulative Gain at k with binary relevance.

    nDCG@k = DCG@k / IDCG@k
    DCG uses gain = 1 for relevant, 0 otherwise, with log2(rank+1) discount.
    """
    if k <= 0:
        return 0.0

    relevant_set = set(relevant)
    if not relevant_set:
        return 0.0

    retrieved_list = list(retrieved)[:k]

    dcg = 0.0
    for rank, item in enumerate(retrieved_list, start=1):
        if item in relevant_set:
            dcg += 1.0 / math.log2(rank + 1)

    ideal_hits = min(len(relevant_set), k)
    idcg = sum(1.0 / math.log2(r + 1) for r in range(1, ideal_hits + 1))

    if idcg == 0.0:
        return 0.0
    return dcg / idcg


def citation_coverage(
    citation_chunk_ids: Iterable[str],
    retrieved_chunk_ids: Iterable[str],
) -> float:
    """
    Fraction of citations that come from the retrieved context.

    Measures whether the LLM cited chunks that were actually provided.
    High coverage indicates faithful grounding.
    """
    citations = list(citation_chunk_ids)
    if not citations:
        return 0.0

    retrieved_set = set(retrieved_chunk_ids)
    hits = sum(1 for c in citations if c in retrieved_set)
    return hits / len(citations)