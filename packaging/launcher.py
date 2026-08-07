"""ScholarMind desktop launcher.

Boots the FastAPI app with uvicorn, opens the default browser at /ui,
and manages the local data directory. Designed to be the entry point
for a PyInstaller-built .exe on Windows (and to remain usable on
Linux/macOS as `python -m packaging.launcher`).

Design goals:

- Zero user configuration for the common case.
- All persistent state lives under a per-user data directory
  (AppData on Windows, XDG on Linux, ~/Library on macOS).
- The .env file lives inside that same directory, so the Settings tab
  and env-based config keep working after packaging.
- No network calls at launch time; the embedding model is downloaded
  lazily on first use by sentence-transformers itself.
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path


def default_data_dir() -> Path:
    """Return the per-user default data directory for ScholarMind."""
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / "ScholarMind"
        return Path.home() / "AppData" / "Local" / "ScholarMind"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ScholarMind"
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / "ScholarMind"
    return Path.home() / ".local" / "share" / "ScholarMind"


REQUIRED_SUBDIRS: tuple[str, ...] = (
    "raw",
    "parsed",
    "qdrant",
    "bm25",
    "graph",
    "workflows",
)

ENV_TEMPLATE = (
    "# ScholarMind local configuration.\n"
    "# Edit via the Settings tab (recommended) or by hand.\n"
    "# Server must be restarted for changes to take effect.\n"
    "\n"
    "# LLM_PROVIDER=\n"
    "# LLM_MODEL=\n"
    "# LLM_API_KEY=\n"
    "# OPENALEX_EMAIL=\n"
    "# SEMANTIC_SCHOLAR_API_KEY=\n"
)


def ensure_data_dir(data_dir: Path) -> Path:
    """Ensure the data directory and required subdirs exist."""
    data_dir = data_dir.expanduser().resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    for name in REQUIRED_SUBDIRS:
        (data_dir / name).mkdir(parents=True, exist_ok=True)
    return data_dir


def ensure_env_file(data_dir: Path) -> Path:
    """Ensure an .env file exists in the data directory. Returns its path."""
    env_path = data_dir / ".env"
    if not env_path.exists():
        env_path.write_text(ENV_TEMPLATE, encoding="utf-8")
    return env_path


def apply_environment(data_dir: Path, env_path: Path) -> None:
    """Wire the environment so pydantic-settings and code paths agree.

    Sets DATA_DIR and points pydantic-settings at our .env file via
    SCHOLARMIND_ENV_FILE (read by scholarmind.config indirectly through
    the default env_file resolution).
    """
    os.environ["DATA_DIR"] = str(data_dir)
    os.environ.setdefault("APP_ENV", "prod")
    # Best-effort: also chdir to the data dir so any relative .env lookups
    # from BaseSettings pick up the right file.
    try:
        os.chdir(str(data_dir))
    except OSError:
        pass
    _ = env_path  # kept for future explicit env-file wiring


def open_browser_when_ready(
    url: str,
    host: str,
    port: int,
    timeout_seconds: float = 20.0,
    poll_interval: float = 0.4,
) -> None:
    """Poll the /health endpoint and open the browser once the server is up.

    Runs in a background thread. Never raises; failures are swallowed so
    they don't take down uvicorn.
    """
    try:
        import urllib.error
        import urllib.request
    except Exception:  # pragma: no cover - stdlib always present
        return

    health_url = f"http://{host}:{port}/health"
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.0) as resp:
                if 200 <= resp.status < 500:
                    break
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(poll_interval)
            continue
        except Exception:
            time.sleep(poll_interval)
            continue
    try:
        webbrowser.open(url)
    except Exception:
        pass


def _print_banner(data_dir: Path, host: str, port: int, ui_url: str) -> None:
    lines = [
        "",
        "ScholarMind is starting...",
        f"  data dir : {data_dir}",
        f"  bind     : http://{host}:{port}",
        f"  open UI  : {ui_url}",
        f"  api docs : http://{host}:{port}/docs",
        "",
        "First run: the embedding model will be downloaded on first",
        "search / analysis. This is a one-time step and requires internet.",
        "Subsequent runs are fully offline.",
        "",
        "Press Ctrl+C to stop.",
        "",
    ]
    print("\n".join(lines))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scholarmind",
        description=(
            "Launch the ScholarMind local server and open the UI in "
            "your default browser."
        ),
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Bind port (default: 8000).",
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help="Override the per-user data directory.",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not auto-open the default browser.",
    )
    return parser


def run(argv: list[str] | None = None) -> int:
    """Programmatic entry point. Returns a process-style exit code."""
    args = build_arg_parser().parse_args(argv)

    data_dir = ensure_data_dir(
        Path(args.data_dir) if args.data_dir else default_data_dir()
    )
    env_path = ensure_env_file(data_dir)
    apply_environment(data_dir, env_path)

    ui_url = f"http://{args.host}:{args.port}/ui"
    _print_banner(data_dir, args.host, args.port, ui_url)

    if not args.no_browser:
        t = threading.Thread(
            target=open_browser_when_ready,
            args=(ui_url, args.host, args.port),
            daemon=True,
        )
        t.start()

    # Import uvicorn lazily so that unit tests can import this module
    # without pulling the full server stack when they just want the
    # helper functions.
    try:
        import uvicorn
    except ImportError:  # pragma: no cover - install-time guard
        print("ERROR: uvicorn is not installed.", file=sys.stderr)
        return 2

    try:
        uvicorn.run(
            "scholarmind.api.app:app",
            host=args.host,
            port=args.port,
            log_level="info",
            reload=False,
            workers=1,
        )
    except KeyboardInterrupt:  # pragma: no cover - user interrupt
        return 0
    return 0


def main() -> None:  # pragma: no cover - thin wrapper for exe entrypoint
    raise SystemExit(run())


if __name__ == "__main__":  # pragma: no cover
    main()
