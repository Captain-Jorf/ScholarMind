# Phase 0 — Setup and Architecture

## Goals

- Establish the engineering skeleton for ScholarMind.
- Provide reproducible configuration, minimal FastAPI surface, and CI.
- Prepare Docker (local + prod) and documentation scaffolding.

## Design Decisions

- Python 3.10.13 as the sole target for compatibility.
- Modular monolith package layout under `src/scholarmind`.
- Configuration via `pydantic-settings` with `.env` support.
- Two Dockerfiles: `Dockerfile` (Iran mirrors) and `Dockerfile.prod` (default).
- Logging via `loguru` for readable output.
- Testing with `pytest` and coverage from day one.

## Implementation

- Package skeleton with subpackages for every planned module.
- FastAPI application with a `/health` endpoint.
- Unit tests for configuration and health endpoint.
- Documentation stubs for roadmap, architecture, and diagrams.

## Testing Approach

- Unit tests only for Phase 0.
- Integration tests will follow when real services are added.

## Problems Encountered

- To be filled after implementation runs on the developer machine.

## Lessons Learned

- To be filled after Phase 0 wrap-up.

## Next Phase

- Phase 1 — Paper Discovery, Upload, and Download.