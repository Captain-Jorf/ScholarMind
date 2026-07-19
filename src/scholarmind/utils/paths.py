"""Path utilities for data directories."""

from pathlib import Path

from scholarmind.config import get_settings


def get_raw_dir() -> Path:
    """Return the path to the raw PDF directory, creating it if needed."""
    path = get_settings().data_dir / "raw"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_parsed_dir() -> Path:
    """Return the path to the parsed data directory, creating it if needed."""
    path = get_settings().data_dir / "parsed"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_path() -> Path:
    """Return the path to the SQLite database file."""
    data = get_settings().data_dir
    data.mkdir(parents=True, exist_ok=True)
    return data / "scholarmind.db"