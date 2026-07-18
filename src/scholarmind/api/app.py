"""FastAPI application entry point for ScholarMind."""

from fastapi import FastAPI

from scholarmind.api.routers import health
from scholarmind.config import get_settings
from scholarmind.logging_setup import configure_logging


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="ScholarMind API",
    )
    app.include_router(health.router)
    return app


app = create_app()