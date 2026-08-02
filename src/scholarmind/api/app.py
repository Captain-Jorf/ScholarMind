"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import FastAPI

from scholarmind.api.dependencies import (
    get_analysis_service,
    get_graph_query_service,
    get_graph_service,
    get_retrieval_service,
)
from scholarmind.api.routers import (
    analysis,
    discovery,
    graph,
    health,
    indexing,
    library,
    parsing,
    retrieval,
)


def create_app() -> FastAPI:
    """Application factory used by tests and uvicorn."""
    application = FastAPI(
        title="ScholarMind",
        version="0.7.0",
        description="On-Demand Multi-Source Research Assistant",
    )

    # Wire dependency overrides for routers with local placeholders
    application.dependency_overrides[retrieval._get_retrieval_service] = (
        get_retrieval_service
    )
    application.dependency_overrides[analysis._get_analysis_service] = (
        get_analysis_service
    )
    application.dependency_overrides[graph._get_graph_service] = (
        get_graph_service
    )
    application.dependency_overrides[graph._get_graph_query_service] = (
        get_graph_query_service
    )

    # Include routers
    application.include_router(health.router)
    application.include_router(discovery.router)
    application.include_router(library.router)
    application.include_router(parsing.router)
    application.include_router(indexing.router)
    application.include_router(retrieval.router)
    application.include_router(analysis.router)
    application.include_router(graph.router)

    return application


app = create_app()




