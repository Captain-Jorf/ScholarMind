# Phase 5 — Structured Analysis, Comparison, Persian Explanation, and Code Generation

**Tag:** `v0.6.0-phase5-structured-analysis`
**Version:** 0.6.0

## Summary

Phase 5 adds three new analysis capabilities to ScholarMind:

1. **Persian Explanation** — grounded Farsi explanation with style selection
2. **Structured Comparison** — side-by-side paper comparison on user-specified aspects
3. **Code Generation** — Python code skeleton from paper method descriptions

All three flows reuse the existing retrieval layer and LLM provider.
No changes to indexing, retrieval, or dependency wiring.

## New Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/analysis/explain-persian` | Persian explanation with style (summary/detailed/bilingual) |
| POST | `/analysis/compare` | Compare two papers on aspects (default: method, results, contribution) |
| POST | `/analysis/generate-code` | Generate Python code from paper methods (skeleton/runnable/pseudocode) |

## Design Decisions

- **Persian style**: user-selectable via `style` field, default `summary`
- **Persian LLM**: prompt-only with existing Llama-3.2-3B-Instruct, no dedicated Persian model
- **Persian citations**: markers stay in English for traceability
- **Persian system prompt**: written in English, instructs LLM to respond in Farsi
- **Compare top_k**: default 3 per side (6 chunks total) to stay within context window
- **Compare output**: JSON-structured, with raw-text fallback on parse failure
- **Compare aspects**: user-provided list with default `["method", "results", "contribution"]`
- **Compare LLM**: single call with both contexts concatenated
- **CodeGen style**: default `skeleton`, field for `runnable` and `pseudocode`
- **CodeGen language**: Python only for v0.6.0
- **CodeGen section filter**: prefers method-related sections, falls back to all chunks
- **Weak-context**: all three flows respect the same threshold (default 0.3)
- **Router**: all endpoints in existing `analysis` router

## New Modules

- `src/scholarmind/persian/` — prompts, schemas, service
- `src/scholarmind/codegen/` — prompts, schemas, service
- `src/scholarmind/analysis/compare.py` — comparison logic

## Test Coverage

- Unit tests for all three services and prompt templates
- Integration tests for all three endpoints
- All tests use FakeLLMProvider, no real LLM calls in CI

## Files Changed

- `src/scholarmind/__init__.py` — version bump 0.5.0 → 0.6.0
- `src/scholarmind/api/app.py` — version bump
- `src/scholarmind/analysis/schemas.py` — CompareRequest, ComparedAspect, CompareResponse
- `src/scholarmind/analysis/prompts.py` — COMPARE_SYSTEM, COMPARE_USER
- `src/scholarmind/analysis/service.py` — explain_persian(), compare(), generate_code()
- `src/scholarmind/api/routers/analysis.py` — 3 new endpoints