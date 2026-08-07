# ScholarMind packaging

This directory contains everything needed to distribute ScholarMind to
non-developer users:

- `launcher.py` — Python entry point that boots the FastAPI app,
  ensures the per-user data directory exists, and opens the UI in the
  default browser.
- `scholarmind.spec` — PyInstaller build spec (added in Part 12).
- `Dockerfile` and `docker-compose.yml` — optional container build
  (added in Part 13).

## Design summary

- Zero-cost / local-first: no cloud services, no paid tooling.
- One artifact per distribution channel:
  - Windows users: a `.exe` built with PyInstaller.
  - Docker users: `docker compose up`.
- Both artifacts share the same launcher entry point.

## Per-user data directory

`launcher.py` chooses a platform-appropriate default:

- Windows: `%LOCALAPPDATA%\ScholarMind`
- macOS: `~/Library/Application Support/ScholarMind`
- Linux: `${XDG_DATA_HOME:-~/.local/share}/ScholarMind`

Subdirectories created on first run:

    raw/         # downloaded / uploaded PDFs
    parsed/      # parsed representations
    qdrant/      # local vector index
    bm25/        # sparse index
    graph/       # knowledge graphs
    workflows/   # SQLite job store

An `.env` file is created in the same directory the first time the
app is launched. Edit it via the **Settings** tab (recommended) or by
hand; restart the server for changes to take effect.

## Running from source

    $env:PYTHONPATH = "E:\PythonProject\ScholarMind\src"
    python -m packaging.launcher --host 127.0.0.1 --port 8000

Add `--no-browser` to skip auto-opening the browser.
Add `--data-dir <path>` to override the per-user location.
