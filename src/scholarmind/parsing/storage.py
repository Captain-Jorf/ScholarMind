"""Persist and load canonical parsed papers as JSON on disk."""

from __future__ import annotations

from pathlib import Path

from scholarmind.parsing.schemas import ParsedPaper
from scholarmind.utils.paths import get_parsed_dir


def parsed_path(paper_id: str) -> Path:
    """Return the JSON path for a paper's parsed representation."""
    return get_parsed_dir() / f"{paper_id}.json"


def save_parsed(paper: ParsedPaper) -> Path:
    """Serialize a ParsedPaper to disk. Returns the file path."""
    path = parsed_path(paper.paper_id)
    path.write_text(
        paper.model_dump_json(indent=2),
        encoding="utf-8",
    )
    return path


def load_parsed(paper_id: str) -> ParsedPaper | None:
    """Load a previously saved ParsedPaper, or None if missing."""
    path = parsed_path(paper_id)
    if not path.exists():
        return None
    return ParsedPaper.model_validate_json(path.read_text(encoding="utf-8"))


def delete_parsed(paper_id: str) -> bool:
    """Delete a paper's parsed JSON. Returns True if a file was removed."""
    path = parsed_path(paper_id)
    if path.exists():
        path.unlink()
        return True
    return False