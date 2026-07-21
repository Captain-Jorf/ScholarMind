"""FastAPI application entry point for ScholarMind."""

from fastapi import FastAPI

from scholarmind.api.routers import discovery, health, indexing, library, parsing
from scholarmind.config import get_settings
from scholarmind.logging_setup import configure_logging


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.3.0",
        description="ScholarMind API",
    )
    app.include_router(health.router)
    app.include_router(discovery.router)
    app.include_router(library.router)
    app.include_router(parsing.router)
    app.include_router(indexing.router)
    return app


app = create_app()