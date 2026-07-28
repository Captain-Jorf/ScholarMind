# Phase 4 — Retrieval Quality and RAG Evaluation

## Goal

Introduce hybrid retrieval and a reproducible evaluation framework so we can
measure whether structure-aware and multi-signal retrieval outperforms the
vanilla dense-RAG baseline built in Phase 3.

This phase produces the first quantitative evidence for the primary research
question of the thesis.

## Scope

- Add sparse retrieval on top of the existing BM25 index.
- Add hybrid retrieval using Reciprocal Rank Fusion (RRF).
- Keep a reranker hook in place for future upgrades (no-op in v0.5.0).
- Ship a reusable evaluation framework with retrieval and grounding metrics.
- Expose the new mode through the existing `/retrieval/search` endpoint.
- Keep the zero-cost, offline-friendly stance intact.

## What Was Not Done

- No cross-encoder reranker in this version. `RerankerHook` is a placeholder
  so that Phase 5+ can plug one in without touching `RetrievalService`.
- No online learning-to-rank.
- No answer-level LLM grading. Grounding is measured with citation coverage
  and weak-context rate, which are cheap and deterministic.

## Design Decisions

### Fusion strategy: RRF

Chosen over weighted score fusion because it is parameter-free and robust
across score scales. Dense cosine similarity and BM25 scores live on very
different scales, so a simple weighted sum needs tuning per corpus. RRF only
uses ranks, which makes the evaluation cleaner and more portable.

Formula used:
score(c) = sum over sources s of 1 / (k + rank_s(c))

text


with `k = 60` by default.

### Retrieval mode selection

`RetrievalRequest` now carries a `mode` field
(`RetrievalMode.DENSE` or `RetrievalMode.HYBRID`).
`RetrievalService.search_chunks()` routes to the correct backend.
If hybrid is requested but no hybrid retriever is wired,
it transparently falls back to dense so tests keep working.

### BM25 search

`BM25Store.search()` was added on top of the existing pickled store.
It rebuilds the in-memory `BM25Okapi` model on load and on every upsert or
delete. Filtering by `paper_ids` happens after ranking, which is fine at
current library sizes.

### Reranker as a hook

The reranker sits after fusion so that future work can add a cross-encoder
or a graph-aware reranker without changing `RetrievalService`. In v0.5.0 it
is a pure no-op and returns the input unchanged.

## Evaluation Framework

### Data sources

Two complementary sources, both zero cost:

1. `data/evaluation/gold_sample.json`
   Manual gold QA pairs versioned in the repo. Currently a small placeholder
   dataset. Intended to be extended as the library grows.

2. `evaluation.synthetic.generate_qa_pairs()`
   Generates one question per detected section using fixed templates. The
   relevant chunk IDs are all chunks that belong to that section. This gives
   us a large evaluation set for free, at the price of realistic diversity.

### Metrics

Retrieval metrics per query:

- `precision_at_k`
- `recall_at_k`
- `mrr`
- `ndcg_at_k`

Answer grounding metrics per query (only when `--run-qa` is set):

- `citation_coverage`
  Fraction of LLM citations that actually come from the retrieved context.
  High values mean the model is not hallucinating citations.
- `weak_context_rate`
  Fraction of queries where the retrieval was too weak and the assistant
  refused to answer. This is an honesty metric.

### Runner

`EvaluationRunner` iterates over `QAPair` objects, calls
`RetrievalService.search_chunks()` in the requested mode, computes the
metrics per query, and aggregates them into an `EvalReport`. When
`analysis_service` is provided and `run_qa=True`, it also calls the QA
service and computes grounding metrics.

### Benchmark CLI
python -m scholarmind.evaluation.benchmark ^
--dataset data/evaluation/gold_sample.json ^
--mode hybrid ^
--top-k 5 ^
--run-qa ^
--output artifacts/eval_report_hybrid.json

text


Reports land under `artifacts/` as JSON and can be diffed across modes to
answer the research question directly.

## API Surface

No new endpoint. The existing `POST /retrieval/search` now accepts:

```json
{
  "query": "self-attention mechanism",
  "top_k": 5,
  "paper_ids": ["paper-1"],
  "mode": "hybrid"
}
mode defaults to dense to preserve Phase 3 behavior.

Files Added
src/scholarmind/retrieval/sparse.py
src/scholarmind/retrieval/hybrid.py
src/scholarmind/retrieval/reranker.py
src/scholarmind/evaluation/__init__.py
src/scholarmind/evaluation/schemas.py
src/scholarmind/evaluation/metrics.py
src/scholarmind/evaluation/synthetic.py
src/scholarmind/evaluation/runner.py
src/scholarmind/evaluation/benchmark.py
data/evaluation/gold_sample.json
tests/unit/test_sparse_retriever.py
tests/unit/test_hybrid_retriever.py
tests/unit/test_reranker_hook.py
tests/unit/test_retrieval_service.py
tests/unit/test_eval_metrics.py
tests/unit/test_eval_synthetic.py
tests/unit/test_eval_runner.py
tests/integration/test_hybrid_flow.py
docs/diagrams/phase_4_pipeline.txt
docs/phases/phase_4_evaluation.md
Files Modified
src/scholarmind/indexing/backends/bm25_store.py — added search().
src/scholarmind/retrieval/schemas.py — added RetrievalMode, top_k.
src/scholarmind/retrieval/service.py — hybrid support, reranker hook.
src/scholarmind/retrieval/__init__.py — new exports.
src/scholarmind/api/dependencies.py — factories for sparse, hybrid, reranker.
src/scholarmind/api/routers/retrieval.py — docstring only.
src/scholarmind/api/app.py — version bump to 0.5.0.
src/scholarmind/__init__.py — version bump to 0.5.0.
tests/unit/test_bm25_store.py — search tests appended.
Answering the Research Question
The thesis question is:

Does structure-aware and graph-enhanced hybrid retrieval improve answer
quality and citation grounding over vanilla dense RAG for AI/ML paper
analysis?

Phase 4 delivers the first half of the answer: hybrid vs dense.
Run the benchmark twice on the same dataset, once per mode, and compare
mean_precision_at_k, mean_recall_at_k, mean_mrr, mean_ndcg_at_k,
mean_citation_coverage, and weak_context_rate.


In next phase : Phase 5 focuses on downstream analysis features
(structured comparison, Persian explanation, code generation)
and does not change the retrieval layer.