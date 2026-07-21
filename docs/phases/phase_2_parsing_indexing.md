# Phase 2 — Document Parsing and Vector Indexing

## Goals

- Convert raw PDFs into a canonical, structure-aware JSON representation.
- Build both dense (Qdrant) and sparse (BM25) indexes over section-aware
  chunks, enabling hybrid retrieval in later phases.

## Design Decisions

- Two-tier parser: `pdfplumber` primary, `pypdf` fallback. Pure Python,
  no Java or native runtime.
- Canonical `ParsedPaper` schema keeps pages, sections, references, and
  quality flags in a single JSON.
- Heuristic section detection tuned for AI/ML paper structure.
- Section-aware chunker preserves section name, index, and page number
  in every chunk. This is the foundation for citation grounding.
- Embeddings via `sentence-transformers` (`bge-small-en-v1.5`) with a
  deterministic `FakeEmbedder` used in tests to avoid model downloads.
- Local file-backed Qdrant collection so no external service is needed
  for development or free-tier deployment.
- BM25 sparse index persisted as a pickle file for simplicity.

## Implementation

- New modules: `parsing/`, `indexing/`, plus routers `parsing.py`
  and `indexing.py`.
- Endpoints:
  - `POST /parsing/parse/{paper_id}`
  - `GET  /parsing/{paper_id}`
  - `POST /indexing/index/{paper_id}`
  - `DELETE /indexing/{paper_id}`
  - `GET  /indexing/stats`

## Testing Approach

- Unit tests cover layout cleanup, section detection, references,
  parsed-storage roundtrips, chunker behavior, fake embedder,
  and both stores.
- Integration tests exercise `/parsing` and `/indexing` end-to-end
  using the minimal PDF fixture and the `FakeEmbedder` to keep
  the suite fast and CI-friendly.

## Problems Encountered

- To be filled after running against real papers.

## Lessons Learned

- To be filled after Phase 2 wrap-up.

## Next Phase

- Phase 3 — Baseline Research Assistant Core (grounded QA + summaries).