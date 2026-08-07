"""Integration tests for the Settings UI tab and API."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.settings_service import (
    EDITABLE_KEYS,
    _mask,
    parse_env_text,
    read_env_file,
    update_env_file,
)


def _patch_env_path(monkeypatch, env_path: Path) -> None:
    """Patch env_file_path in both the service and the router that imported it."""
    monkeypatch.setattr(
        "scholarmind.api.settings_service.env_file_path",
        lambda: env_path,
    )
    monkeypatch.setattr(
        "scholarmind.api.routers.settings.env_file_path",
        lambda: env_path,
    )


class TestSettingsPageRender:
    def test_get_settings_page_returns_200(self):
        client = TestClient(app)
        r = client.get("/ui/settings")
        assert r.status_code == 200

    def test_page_has_form_and_sections(self):
        client = TestClient(app)
        r = client.get("/ui/settings")
        html = r.text
        assert 'id="sm-settings-form"' in html
        assert 'id="sm-settings-editable"' in html
        assert 'id="sm-settings-readonly"' in html
        assert 'id="sm-settings-env-path"' in html
        assert 'id="sm-settings-save"' in html
        assert 'id="sm-settings-reload"' in html
        assert "Restart" in html or "restart" in html


class TestSettingsServiceHelpers:
    def test_parse_env_text_basic(self):
        text = (
            "# comment\n"
            "APP_ENV=dev\n"
            "LLM_MODEL=llama-3.2\n"
            "\n"
            "export OPENALEX_EMAIL=user@example.com\n"
            'LLM_API_KEY="secret with space"\n'
        )
        parsed = parse_env_text(text)
        assert parsed["APP_ENV"] == "dev"
        assert parsed["LLM_MODEL"] == "llama-3.2"
        assert parsed["OPENALEX_EMAIL"] == "user@example.com"
        assert parsed["LLM_API_KEY"] == "secret with space"

    def test_mask_short_value(self):
        assert _mask("") == ""
        assert _mask("abcd") == "****"
        assert _mask("abcdefghij") == "****ghij"

    def test_update_env_file_merges_and_persists(self, tmp_path: Path):
        env_path = tmp_path / ".env"
        env_path.write_text("APP_ENV=dev\nLLM_MODEL=old\n", encoding="utf-8")

        result = update_env_file(
            {
                "LLM_MODEL": "new-model",
                "LLM_API_KEY": "sk-xyz",
                "IGNORED_KEY": "should_not_persist",
            },
            path=env_path,
        )
        assert result["LLM_MODEL"] == "new-model"
        assert result["LLM_API_KEY"] == "sk-xyz"
        assert result["APP_ENV"] == "dev"
        assert "IGNORED_KEY" not in result

        reread = read_env_file(env_path)
        assert reread["LLM_MODEL"] == "new-model"
        assert reread["LLM_API_KEY"] == "sk-xyz"
        assert reread["APP_ENV"] == "dev"


class TestSettingsApi:
    def test_get_config_returns_view(self, tmp_path: Path, monkeypatch):
        env_path = tmp_path / ".env"
        env_path.write_text(
            "LLM_MODEL=llama-3.2\n"
            "LLM_API_KEY=sk-abcd1234\n"
            "OPENALEX_EMAIL=user@example.com\n",
            encoding="utf-8",
        )
        _patch_env_path(monkeypatch, env_path)

        client = TestClient(app)
        r = client.get("/settings/config")
        assert r.status_code == 200
        data = r.json()

        assert data["env_file"] == str(env_path)
        assert set(data["editable_keys"]) == set(EDITABLE_KEYS)

        editable = data["editable"]
        assert editable["LLM_MODEL"]["value"] == "llama-3.2"
        assert editable["LLM_MODEL"]["masked"] is False

        assert editable["LLM_API_KEY"]["masked"] is True
        assert editable["LLM_API_KEY"]["value"] == ""
        assert "1234" in editable["LLM_API_KEY"]["display"]

    def test_patch_config_writes_env_and_reports_restart(
        self, tmp_path: Path, monkeypatch
    ):
        env_path = tmp_path / ".env"
        env_path.write_text("APP_ENV=dev\n", encoding="utf-8")
        _patch_env_path(monkeypatch, env_path)

        client = TestClient(app)
        r = client.patch(
            "/settings/config",
            json={
                "LLM_PROVIDER": "openai",
                "LLM_MODEL": "gpt-4o-mini",
                "LLM_API_KEY": "sk-newkey",
                "OPENALEX_EMAIL": "me@example.com",
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "saved"
        assert data["restart_required"] is True
        assert set(data["updated_keys"]) == {
            "LLM_PROVIDER",
            "LLM_MODEL",
            "LLM_API_KEY",
            "OPENALEX_EMAIL",
        }

        persisted = read_env_file(env_path)
        assert persisted["APP_ENV"] == "dev"
        assert persisted["LLM_PROVIDER"] == "openai"
        assert persisted["LLM_MODEL"] == "gpt-4o-mini"
        assert persisted["LLM_API_KEY"] == "sk-newkey"
        assert persisted["OPENALEX_EMAIL"] == "me@example.com"

    def test_patch_config_ignores_unknown_keys(
        self, tmp_path: Path, monkeypatch
    ):
        env_path = tmp_path / ".env"
        env_path.write_text("", encoding="utf-8")
        _patch_env_path(monkeypatch, env_path)

        client = TestClient(app)
        r = client.patch(
            "/settings/config",
            json={"NOT_A_REAL_KEY": "value", "LLM_MODEL": "abc"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["updated_keys"] == ["LLM_MODEL"]
        persisted = read_env_file(env_path)
        assert persisted["LLM_MODEL"] == "abc"
        assert "NOT_A_REAL_KEY" not in persisted


class TestStaticAssetsUpdatedForSettings:
    def test_app_js_contains_settings_hook(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "sm-settings-form" in r.text
        assert "/settings/config" in r.text

    def test_app_css_contains_settings_styles(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert ".sm-settings-grid" in r.text
        assert ".sm-settings-row" in r.text
