"""LLM provider abstraction with pluggable backends.

Default: HuggingFace Inference API (free tier).
Fallback: FakeLLMProvider (for tests and when no key is available).
Optional BYO: OpenAI / Anthropic via settings.
"""

from __future__ import annotations

import abc
import os
from typing import Any

import httpx
from loguru import logger

from scholarmind.analysis.errors import LLMProviderError


class BaseLLMProvider(abc.ABC):
    """Abstract base class for LLM providers."""

    @abc.abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> str:
        """Generate a text completion.

        Args:
            system_prompt: System-level instruction.
            user_prompt: User-level prompt with context.
            max_tokens: Maximum output tokens.
            temperature: Sampling temperature.

        Returns:
            Generated text string.
        """


class FakeLLMProvider(BaseLLMProvider):
    """Deterministic fake provider for testing.

    Returns a fixed response that includes citation markers so tests
    can verify grounding logic without a real LLM.
    """

    FIXED_RESPONSE = (
        "Based on the provided context, the main contribution is the proposed method. "
        "[TestPaper, introduction, p.1]"
    )

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> str:
        logger.debug("FakeLLMProvider.generate called")
        return self.FIXED_RESPONSE


_USE_FAKE_LLM: bool = False


def use_fake_llm(flag: bool = True) -> None:
    """Toggle the global fake-LLM flag (used by tests)."""
    global _USE_FAKE_LLM  # noqa: PLW0603
    _USE_FAKE_LLM = flag


def is_fake_llm() -> bool:
    """Return current fake-LLM flag state."""
    return _USE_FAKE_LLM


class HuggingFaceLLMProvider(BaseLLMProvider):
    """HuggingFace Inference API provider (free tier).

    Requires HF_TOKEN environment variable.
    Default model: meta-llama/Llama-3.2-3B-Instruct
    Configurable via LLM_MODEL env var.
    """

    API_URL = "https://api-inference.huggingface.co/models/{model}"

    def __init__(
        self,
        model: str | None = None,
        token: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.model = model or os.getenv(
            "LLM_MODEL", "meta-llama/Llama-3.2-3B-Instruct"
        )
        self.token = token or os.getenv("HF_TOKEN", "")
        self.timeout = timeout

        if not self.token:
            raise LLMProviderError(
                "HF_TOKEN is required for HuggingFaceLLMProvider. "
                "Set it in .env or environment variables."
            )

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> str:
        url = self.API_URL.format(model=self.model)
        headers = {"Authorization": f"Bearer {self.token}"}

        prompt = f"<|system|>\n{system_prompt}\n<|user|>\n{user_prompt}\n<|assistant|>\n"

        payload: dict[str, Any] = {
            "inputs": prompt,
            "parameters": {
                "max_new_tokens": max_tokens,
                "temperature": max(temperature, 0.01),
                "return_full_text": False,
            },
        }

        try:
            response = httpx.post(
                url,
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LLMProviderError(
                f"HuggingFace API returned {exc.response.status_code}: "
                f"{exc.response.text[:200]}"
            ) from exc
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"HuggingFace API request failed: {exc}"
            ) from exc

        return self._parse_response(response.json())

    @staticmethod
    def _parse_response(data: Any) -> str:
        """Extract generated text from HF Inference API response."""
        if isinstance(data, list) and len(data) > 0:
            first = data[0]
            if isinstance(first, dict) and "generated_text" in first:
                return str(first["generated_text"]).strip()

        if isinstance(data, dict):
            if "generated_text" in data:
                return str(data["generated_text"]).strip()
            if "error" in data:
                raise LLMProviderError(f"HuggingFace API error: {data['error']}")

        raise LLMProviderError(f"Unexpected HF response format: {str(data)[:200]}")


def build_llm_provider() -> BaseLLMProvider:
    """Factory function to create an appropriate LLM provider.

    Priority:
    1. If fake-LLM flag is set (tests) -> FakeLLMProvider
    2. If HF_TOKEN is available -> HuggingFaceLLMProvider
    3. Fallback -> FakeLLMProvider with warning
    """
    if is_fake_llm():
        logger.debug("Using FakeLLMProvider (test mode)")
        return FakeLLMProvider()

    hf_token = os.getenv("HF_TOKEN", "")
    if hf_token:
        logger.info("Using HuggingFaceLLMProvider with model={}", os.getenv(
            "LLM_MODEL", "meta-llama/Llama-3.2-3B-Instruct"
        ))
        return HuggingFaceLLMProvider(token=hf_token)

    logger.warning(
        "No LLM API key found. Falling back to FakeLLMProvider. "
        "Set HF_TOKEN in .env for real LLM inference."
    )
    return FakeLLMProvider()