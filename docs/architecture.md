# ScholarMind Architecture (Skeleton)

This document will grow across phases. For Phase 0, only the skeleton
package layout is committed.

## Package layout

- `src/scholarmind/api` — FastAPI application and routers
- `src/scholarmind/discovery` — Multi-source paper discovery
- `src/scholarmind/ingestion` — PDF download and upload handling
- `src/scholarmind/parsing` — PDF parsing and canonical JSON
- `src/scholarmind/indexing` — Chunking and vector index integration
- `src/scholarmind/retrieval` — Dense, sparse, hybrid retrieval
- `src/scholarmind/analysis` — LLM-powered analysis and summarization
- `src/scholarmind/persian` — Persian translation and explanation
- `src/scholarmind/codegen` — Educational method-to-code generation
- `src/scholarmind/graph` — Knowledge graph construction and queries
- `src/scholarmind/evaluation` — RAG and pipeline evaluation harness
- `src/scholarmind/orchestration` — LangGraph workflows and SSE
- `src/scholarmind/ui` — UI wiring
- `src/scholarmind/utils` — Shared utilities


