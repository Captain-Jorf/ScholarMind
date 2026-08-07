"""FastAPI application entry point."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from scholarmind.api.dependencies import (
    get_analysis_service,
    get_graph_query_service,
    get_graph_service,
    get_orchestration_service,
    get_paper_repository,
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
    workflows,
)
from scholarmind.api.routers import (
    settings as settings_router,
)
from scholarmind.ui import routes as ui_routes


def create_app() -> FastAPI:
    """Application factory used by tests and uvicorn."""
    application = FastAPI(
        title="ScholarMind",
        version="0.8.0",
        description="On-Demand Multi-Source Research Assistant",
    )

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
    application.dependency_overrides[workflows._get_orchestration_service] = (
        get_orchestration_service
    )
    application.dependency_overrides[ui_routes._get_orchestration_service] = (
        get_orchestration_service
    )
    application.dependency_overrides[ui_routes._get_paper_repository] = (
        get_paper_repository
    )

    static_dir = Path(__file__).resolve().parent.parent / "ui" / "static"
    application.mount(
        "/ui-static",
        StaticFiles(directory=str(static_dir)),
        name="ui-static",
    )

    application.include_router(health.router)
    application.include_router(discovery.router)
    application.include_router(library.router)
    application.include_router(parsing.router)
    application.include_router(indexing.router)
    application.include_router(retrieval.router)
    application.include_router(analysis.router)
    application.include_router(graph.router)
    application.include_router(workflows.router)
    application.include_router(settings_router.router)
    application.include_router(ui_routes.router)

    return application


app = create_app()
