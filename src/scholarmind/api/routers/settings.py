"""API router for reading and updating user-configurable settings."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from scholarmind.api.settings_service import (
    EDITABLE_KEYS,
    build_view,
    env_file_path,
    read_env_file,
    update_env_file,
)

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingsUpdateRequest(BaseModel):
    """Partial update payload for editable settings.

    Only keys in EDITABLE_KEYS are honored. Unknown keys are ignored.
    Empty strings are allowed and treated as "clear this setting".
    """

    model_config = ConfigDict(extra="allow")

    LLM_PROVIDER: str | None = Field(default=None)
    LLM_MODEL: str | None = Field(default=None)
    LLM_API_KEY: str | None = Field(default=None)
    OPENALEX_EMAIL: str | None = Field(default=None)
    SEMANTIC_SCHOLAR_API_KEY: str | None = Field(default=None)


class SettingsViewResponse(BaseModel):
    """Client-safe view of current settings."""

    editable: dict
    read_only: dict
    env_file: str
    editable_keys: list[str]


class SettingsUpdateResponse(BaseModel):
    """Response after an update. Notes that restart is required."""

    status: str
    updated_keys: list[str]
    env_file: str
    restart_required: bool


@router.get("/config", response_model=SettingsViewResponse)
def get_config() -> SettingsViewResponse:
    """Return the current user-editable settings (with sensitive values masked)."""
    env = read_env_file()
    view = build_view(env)
    return SettingsViewResponse(
        editable=view["editable"],
        read_only=view["read_only"],
        env_file=str(env_file_path()),
        editable_keys=list(EDITABLE_KEYS),
    )


@router.patch("/config", response_model=SettingsUpdateResponse)
def patch_config(body: SettingsUpdateRequest) -> SettingsUpdateResponse:
    """Merge editable settings into the .env file.

    Only keys in EDITABLE_KEYS take effect. Others are ignored.
    Server restart is required for changes to take effect.
    """
    payload = body.model_dump(exclude_none=True)
    updates = {k: v for k, v in payload.items() if k in EDITABLE_KEYS}
    update_env_file(updates)
    return SettingsUpdateResponse(
        status="saved",
        updated_keys=sorted(updates.keys()),
        env_file=str(env_file_path()),
        restart_required=True,
    )
