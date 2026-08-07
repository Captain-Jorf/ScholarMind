"""Unit tests for the packaging launcher.

These tests only cover the pure-Python helpers (path resolution,
subdir creation, arg parsing, .env bootstrap). They intentionally
do not start uvicorn.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest


@pytest.fixture()
def launcher_module():
    """Import the launcher module fresh for each test."""
    packaging_root = Path(__file__).resolve().parents[1] / "packaging"
    sys.path.insert(0, str(packaging_root))
    try:
        import importlib

        import launcher as mod  # type: ignore

        importlib.reload(mod)
        yield mod
    finally:
        try:
            sys.path.remove(str(packaging_root))
        except ValueError:
            pass


class TestDefaultDataDir:
    def test_returns_absolute_path(self, launcher_module):
        p = launcher_module.default_data_dir()
        assert isinstance(p, Path)
        assert p.is_absolute()

    def test_uses_localappdata_on_windows(
        self, launcher_module, monkeypatch, tmp_path
    ):
        if not sys.platform.startswith("win"):
            pytest.skip("windows-specific check")
        fake = tmp_path / "FakeLocalAppData"
        fake.mkdir()
        monkeypatch.setenv("LOCALAPPDATA", str(fake))
        p = launcher_module.default_data_dir()
        assert str(p).startswith(str(fake))
        assert p.name == "ScholarMind"


class TestEnsureDataDir:
    def test_creates_all_subdirs(self, launcher_module, tmp_path):
        target = tmp_path / "sm-data"
        result = launcher_module.ensure_data_dir(target)
        assert result == target.resolve()
        for name in launcher_module.REQUIRED_SUBDIRS:
            assert (result / name).is_dir()

    def test_is_idempotent(self, launcher_module, tmp_path):
        target = tmp_path / "sm-data"
        launcher_module.ensure_data_dir(target)
        launcher_module.ensure_data_dir(target)
        for name in launcher_module.REQUIRED_SUBDIRS:
            assert (target / name).is_dir()


class TestEnsureEnvFile:
    def test_creates_template_when_missing(self, launcher_module, tmp_path):
        target = tmp_path / "sm-data"
        launcher_module.ensure_data_dir(target)
        env_path = launcher_module.ensure_env_file(target)
        assert env_path == target / ".env"
        assert env_path.exists()
        content = env_path.read_text(encoding="utf-8")
        assert "LLM_PROVIDER" in content
        assert "LLM_MODEL" in content
        assert "OPENALEX_EMAIL" in content

    def test_does_not_overwrite_existing(self, launcher_module, tmp_path):
        target = tmp_path / "sm-data"
        launcher_module.ensure_data_dir(target)
        env_path = target / ".env"
        env_path.write_text("LLM_MODEL=custom\n", encoding="utf-8")
        result = launcher_module.ensure_env_file(target)
        assert result == env_path
        assert env_path.read_text(encoding="utf-8") == "LLM_MODEL=custom\n"


class TestApplyEnvironment:
    def test_sets_data_dir_env_var(
        self, launcher_module, tmp_path, monkeypatch
    ):
        monkeypatch.delenv("DATA_DIR", raising=False)
        target = launcher_module.ensure_data_dir(tmp_path / "sm-data")
        env_path = launcher_module.ensure_env_file(target)
        launcher_module.apply_environment(target, env_path)
        import os

        assert os.environ["DATA_DIR"] == str(target)


class TestArgParser:
    def test_defaults(self, launcher_module):
        parser = launcher_module.build_arg_parser()
        args = parser.parse_args([])
        assert args.host == "127.0.0.1"
        assert args.port == 8000
        assert args.no_browser is False
        assert args.data_dir is None

    def test_custom_args(self, launcher_module):
        parser = launcher_module.build_arg_parser()
        args = parser.parse_args(
            ["--host", "0.0.0.0", "--port", "9000",
             "--data-dir", "C:\\tmp\\d", "--no-browser"]
        )
        assert args.host == "0.0.0.0"
        assert args.port == 9000
        assert args.data_dir == "C:\\tmp\\d"
        assert args.no_browser is True
