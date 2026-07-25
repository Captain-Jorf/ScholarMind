"""Unit tests for LLM providers."""

from __future__ import annotations

import pytest

from scholarmind.analysis.errors import LLMProviderError
from scholarmind.analysis.llm_provider import (
    BaseLLMProvider,
    FakeLLMProvider,
    HuggingFaceLLMProvider,
    build_llm_provider,
    is_fake_llm,
    use_fake_llm,
)


def test_fake_provider_returns_fixed_response():
    """FakeLLMProvider returns a deterministic response."""
    provider = FakeLLMProvider()
    result = provider.generate("system", "user")
    assert "TestPaper" in result
    assert "introduction" in result
    assert "p.1" in result


def test_fake_provider_is_base():
    """FakeLLMProvider is a BaseLLMProvider."""
    provider = FakeLLMProvider()
    assert isinstance(provider, BaseLLMProvider)


def test_use_fake_llm_toggle():
    """use_fake_llm toggles the global flag."""
    use_fake_llm(True)
    assert is_fake_llm() is True
    use_fake_llm(False)
    assert is_fake_llm() is False
    # Reset for other tests
    use_fake_llm(True)


def test_build_provider_returns_fake_when_flag_set():
    """build_llm_provider returns FakeLLMProvider when flag is set."""
    use_fake_llm(True)
    provider = build_llm_provider()
    assert isinstance(provider, FakeLLMProvider)


def test_build_provider_returns_fake_when_no_token(monkeypatch):
    """build_llm_provider returns FakeLLMProvider when no HF_TOKEN."""
    use_fake_llm(False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    provider = build_llm_provider()
    assert isinstance(provider, FakeLLMProvider)
    # Reset
    use_fake_llm(True)


def test_hf_provider_requires_token():
    """HuggingFaceLLMProvider raises if no token provided."""
    with pytest.raises(LLMProviderError, match="HF_TOKEN"):
        HuggingFaceLLMProvider(token="")


def test_hf_provider_init_with_token():
    """HuggingFaceLLMProvider initializes with valid token."""
    provider = HuggingFaceLLMProvider(token="test-token-123")
    assert provider.model == "meta-llama/Llama-3.2-3B-Instruct"
    assert provider.token == "test-token-123"