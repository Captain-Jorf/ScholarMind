"""Helpers to read/write the .env file used by pydantic-settings.

This module powers the Settings UI tab. It:

- Reads the current on-disk .env file (project root).
- Masks sensitive values before returning them to the client.
- Merges partial updates back into the .env file, preserving other keys.

Runtime effect is intentionally deferred: after writing, users must restart
the server for changes to take effect. This keeps the code base simple and
avoids the risk of half-applied config changes at runtime.
"""

from __future__ import annotations

from pathlib import Path

# Fields exposed on the Settings tab. Order matters for UI rendering.
EDITABLE_KEYS: tuple[str, ...] = (
    "LLM_PROVIDER",
    "LLM_MODEL",
    "LLM_API_KEY",
    "OPENALEX_EMAIL",
    "SEMANTIC_SCHOLAR_API_KEY",
)

# Keys whose values must never leave the server unmasked.
SENSITIVE_KEYS: frozenset[str] = frozenset({
    "LLM_API_KEY",
    "SEMANTIC_SCHOLAR_API_KEY",
    "QDRANT_API_KEY",
})

# Read-only informational keys shown on the tab.
READ_ONLY_KEYS: tuple[str, ...] = (
    "APP_ENV",
    "APP_HOST",
    "APP_PORT",
    "DATA_DIR",
    "ARTIFACTS_DIR",
    "QDRANT_URL",
    "QDRANT_COLLECTION",
)


def _project_root() -> Path:
    """Return the ScholarMind repo root (parent of src/)."""
    return Path(__file__).resolve().parents[3]


def env_file_path() -> Path:
    """Path to the .env file used by pydantic-settings."""
    return _project_root() / ".env"


def _mask(value: str) -> str:
    """Mask a sensitive value, showing only the last 4 characters."""
    if not value:
        return ""
    if len(value) <= 4:
        return "****"
    return "****" + value[-4:]


def parse_env_text(text: str) -> dict[str, str]:
    """Parse a .env-style file into a dict.

    Ignores blank lines and comments. Supports optional 'export ' prefix.
    Values are taken literally (no shell interpolation) and quotes are stripped.
    """
    out: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        out[key] = value
    return out


def read_env_file(path: Path | None = None) -> dict[str, str]:
    """Read the .env file as a plain dict, or empty dict if missing."""
    path = path or env_file_path()
    if not path.exists():
        return {}
    return parse_env_text(path.read_text(encoding="utf-8"))


def build_view(env: dict[str, str]) -> dict[str, dict[str, str]]:
    """Build a client-safe view of the .env for the Settings UI.

    Structure:
        {
          "editable": { KEY: {"value": "...", "masked": bool, "display": "..."} },
          "read_only": { KEY: "value" },
          "env_file": "/abs/path/to/.env",
        }
    """
    editable: dict[str, dict[str, str]] = {}
    for key in EDITABLE_KEYS:
        value = env.get(key, "")
        is_sensitive = key in SENSITIVE_KEYS
        display = _mask(value) if is_sensitive else value
        editable[key] = {
            "value": value if not is_sensitive else "",
            "masked": is_sensitive,
            "display": display,
        }
    read_only: dict[str, str] = {k: env.get(k, "") for k in READ_ONLY_KEYS}
    return {"editable": editable, "read_only": read_only}


def _serialize_env(env: dict[str, str]) -> str:
    """Serialize a dict back into .env text. Sorted for stable diffs."""
    lines = []
    for key in sorted(env):
        value = env[key]
        if any(ch in value for ch in (" ", "#", "\"", "'", "=")):
            escaped = value.replace('"', '\\"')
            lines.append(f'{key}="{escaped}"')
        else:
            lines.append(f"{key}={value}")
    return "\n".join(lines) + "\n"


def update_env_file(
    updates: dict[str, str],
    path: Path | None = None,
) -> dict[str, str]:
    """Merge updates into the .env file. Returns the resulting env dict.

    - Only keys in EDITABLE_KEYS are honored; others are silently dropped.
    - Empty-string values are preserved (allows clearing a key).
    - Existing keys not present in `updates` are kept untouched.
    """
    path = path or env_file_path()
    current = read_env_file(path)
    for key, value in updates.items():
        if key not in EDITABLE_KEYS:
            continue
        current[key] = value or ""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_serialize_env(current), encoding="utf-8")
    return current
