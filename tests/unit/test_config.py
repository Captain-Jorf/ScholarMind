"""Unit tests for the configuration module."""

from scholarmind.config import get_settings


def test_default_settings_load():
    settings = get_settings()
    assert settings.app_name == "ScholarMind"
    assert settings.app_port == 8000
    assert settings.qdrant_collection == "scholarmind_chunks"