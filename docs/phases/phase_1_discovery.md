# Phase 1 — Paper Discovery, Upload, and Download

## Goals

- Turn ScholarMind's input surface into a real discovery + ingestion layer.
- Support both topic-driven search across multiple sources and manual
  PDF upload, and persist everything in a workspace library.

## Design Decisions

- Unified `Paper` schema across all connectors, backed by pydantic.
- Connectors implement a single `BaseConnector` interface.
- Deduplication is layered: DOI, then arXiv ID, then normalized title + year.
- OA resolution prefers arXiv PDFs; Unpaywall is optional.
- SQLite via SQLAlchemy ORM as the workspace library store.
- Async I/O is not required yet; blocking HTTP with tenacity retries
  is simpler and enough for Phase 1.

## Implementation

- New modules: `discovery/`, `ingestion/`, `utils/`, and API routers
  `discovery.py` and `library.py`.
- Endpoints:
  - `POST /discovery/search`
  - `POST /discovery/download`
  - `POST /library/upload`
  - `GET  /library/papers`
  - `GET  /library/papers/{id}`
  - `DELETE /library/papers/{id}`

## Testing Approach

- Unit tests cover connectors' parsers, deduplication, OA resolver,
  PDF validator, repository, and text utils.
- Integration tests spin up the FastAPI app with an isolated SQLite
  file per test via a `conftest.py` fixture.
- Real API calls are skipped unless `SCHOLARMIND_LIVE_TESTS=1`.

## Problems Encountered

- To be filled after real-run validation.

## Lessons Learned

- To be filled after Phase 1 wrap-up.

## Next Phase

- Phase 2 — Document Parsing and Vector Indexing.