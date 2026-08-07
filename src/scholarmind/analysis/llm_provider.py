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

    FIXED_RESPONSE_FA = (
        "بر اساس متن ارائه شده، ایده اصلی مقاله یک روش پیشنهادی جدید است که بهبود قابل توجهی در نتایج نشان می‌دهد. "
        "[TestPaper, introduction, p.1]"
    )

    FIXED_RESPONSE_CODE = (
        "def proposed_method(x):\n"
        "    \"\"\"Skeleton implementation based on the paper method.\"\"\"\n"
        "    # TODO: implement based on context\n"
        "    return x\n"
        "# [TestPaper, method, p.2]"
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
        # Detect Persian request by system prompt or style hint
        sys_low = system_prompt.lower()
        user_low = user_prompt.lower()
        if "persian" in sys_low or "farsi" in sys_low or "فارسی" in user_prompt:
            return self.FIXED_RESPONSE_FA
        if "generates python code" in sys_low or "code" in sys_low and "python" in user_low:
            # For code generation provide code skeleton
            return self.FIXED_RESPONSE_CODE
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

    Supports:
    - HF_TOKEN or LLM_API_KEY env
    - LLM_MODEL env (default: meta-llama/Llama-3.2-3B-Instruct)
    - New and legacy inference endpoints
    """

    API_URL_TEMPLATES = [
        "https://api-inference.huggingface.co/models/{model}",
        "https://router.huggingface.co/hf-inference/models/{model}",
    ]

    def __init__(
        self,
        model: str | None = None,
        token: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.model = model or os.getenv("LLM_MODEL", "") or os.getenv(
            "HF_MODEL", "meta-llama/Llama-3.2-3B-Instruct"
        )
        self.token = (
            token
            or os.getenv("HF_TOKEN", "")
            or os.getenv("LLM_API_KEY", "")
            or os.getenv("HUGGINGFACE_API_KEY", "")
        )
        self.timeout = timeout

        if not self.token:
            raise LLMProviderError(
                "HF_TOKEN / LLM_API_KEY is required for HuggingFaceLLMProvider. "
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
        # Build a Llama-3 style chat prompt that works for most instruct models
        # Also keep fallback generic format
        chat_prompt = (
            f"<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n"
            f"{system_prompt}<|eot_id|>"
            f"<|start_header_id|>user<|end_header_id|>\n"
            f"{user_prompt}<|eot_id|>"
            f"<|start_header_id|>assistant<|end_header_id|>\n"
        )

        payloads = [
            {
                "inputs": chat_prompt,
                "parameters": {
                    "max_new_tokens": max_tokens,
                    "temperature": max(temperature, 0.01),
                    "return_full_text": False,
                    "stop": ["<|eot_id|>"],
                },
            },
            {
                "inputs": f"System: {system_prompt}\nUser: {user_prompt}\nAssistant:",
                "parameters": {
                    "max_new_tokens": max_tokens,
                    "temperature": max(temperature, 0.01),
                    "return_full_text": False,
                },
            },
        ]

        headers = {"Authorization": f"Bearer {self.token}"}
        last_error: Exception | None = None

        for base_url in self.API_URL_TEMPLATES:
            url = base_url.format(model=self.model)
            for payload in payloads:
                try:
                    response = httpx.post(
                        url,
                        json=payload,
                        headers=headers,
                        timeout=self.timeout,
                    )
                    # Handle 503 model loading retry hint
                    if response.status_code == 503:
                        try:
                            j = response.json()
                            if isinstance(j, dict) and "estimated_time" in j:
                                logger.info(f"Model loading, waiting {j.get('estimated_time')}s")
                        except Exception:
                            pass
                        # Don't fail immediately, try next template/payload or fallback
                        last_error = LLMProviderError(
                            f"HuggingFace model loading (503): {response.text[:200]}"
                        )
                        continue
                    response.raise_for_status()
                    return self._parse_response(response.json())
                except httpx.HTTPStatusError as exc:
                    last_error = LLMProviderError(
                        f"HuggingFace API returned {exc.response.status_code}: "
                        f"{exc.response.text[:300]}"
                    )
                    # If 401/403, no point retrying
                    if exc.response.status_code in (401, 403):
                        raise last_error from exc
                except httpx.RequestError as exc:
                    last_error = LLMProviderError(
                        f"HuggingFace API request failed: {exc}"
                    )
                except LLMProviderError as exc:
                    last_error = exc

        if last_error:
            raise last_error
        raise LLMProviderError("HuggingFace API failed after retries")

    @staticmethod
    def _parse_response(data: Any) -> str:
        """Extract generated text from HF Inference API response."""
        if isinstance(data, list) and len(data) > 0:
            first = data[0]
            if isinstance(first, dict) and "generated_text" in first:
                return str(first["generated_text"]).strip()
            # Some newer endpoints return {"role": "...", "content": "..."} style
            if isinstance(first, dict) and "content" in first:
                return str(first["content"]).strip()

        if isinstance(data, dict):
            if "generated_text" in data:
                return str(data["generated_text"]).strip()
            if "content" in data:
                return str(data["content"]).strip()
            # OpenAI-compatible chat completion style
            if "choices" in data and isinstance(data["choices"], list) and data["choices"]:
                choice = data["choices"][0]
                if isinstance(choice, dict):
                    if "message" in choice and isinstance(choice["message"], dict):
                        return str(choice["message"].get("content", "")).strip()
                    if "text" in choice:
                        return str(choice["text"]).strip()
            if "error" in data:
                raise LLMProviderError(f"HuggingFace API error: {data['error']}")

        raise LLMProviderError(f"Unexpected HF response format: {str(data)[:400]}")


class OpenAILikeLLMProvider(BaseLLMProvider):
    """Generic OpenAI-compatible provider (OpenAI, DeepSeek, etc).

    Reads LLM_PROVIDER, LLM_MODEL, LLM_API_KEY, LLM_BASE_URL (optional).
    """

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.getenv("LLM_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
        self.base_url = (
            base_url
            or os.getenv("LLM_BASE_URL", "")
            or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        ).rstrip("/")
        self.timeout = timeout
        if not self.api_key:
            raise LLMProviderError("LLM_API_KEY / OPENAI_API_KEY required for OpenAI provider")

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=self.timeout)
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices", [])
            if choices and isinstance(choices, list):
                msg = choices[0].get("message", {})
                content = msg.get("content", "")
                if content:
                    return content.strip()
            raise LLMProviderError(f"Unexpected OpenAI response: {str(data)[:400]}")
        except httpx.HTTPStatusError as exc:
            raise LLMProviderError(
                f"OpenAI API returned {exc.response.status_code}: {exc.response.text[:300]}"
            ) from exc
        except httpx.RequestError as exc:
            raise LLMProviderError(f"OpenAI API request failed: {exc}") from exc


def build_llm_provider() -> BaseLLMProvider:
    """Factory function to create an appropriate LLM provider.

    Priority:
    1. fake-LLM flag (tests) -> Fake
    2. LLM_PROVIDER env explicit -> openai / huggingface
    3. HF_TOKEN / LLM_API_KEY present -> try OpenAI-like first if base_url is openai-like, else HF
    4. Fallback -> Fake with warning
    """
    if is_fake_llm():
        logger.debug("Using FakeLLMProvider (test mode)")
        return FakeLLMProvider()

    provider_hint = os.getenv("LLM_PROVIDER", "").lower().strip()
    hf_token = os.getenv("HF_TOKEN", "") or os.getenv("LLM_API_KEY", "") or os.getenv("HUGGINGFACE_API_KEY", "")
    openai_key = os.getenv("OPENAI_API_KEY", "") or os.getenv("LLM_API_KEY", "")

    # Explicit provider selection
    if provider_hint in ("openai", "deepseek", "openai-like", "openai_compatible"):
        if openai_key:
            try:
                logger.info("Using OpenAILikeLLMProvider model={}", os.getenv("LLM_MODEL", "gpt-4o-mini"))
                return OpenAILikeLLMProvider(api_key=openai_key)
            except LLMProviderError as exc:
                logger.warning(f"OpenAI provider init failed: {exc}")

    if provider_hint in ("huggingface", "hf", "hugging_face", "llama"):
        if hf_token:
            try:
                logger.info("Using HuggingFaceLLMProvider with model={}", os.getenv("LLM_MODEL", "meta-llama/Llama-3.2-3B-Instruct"))
                return HuggingFaceLLMProvider(token=hf_token)
            except LLMProviderError as exc:
                logger.warning(f"HF provider init failed: {exc}")

    # Auto-detect
    # Prefer HF if token looks like hf_ or model contains llama
    if hf_token:
        model = os.getenv("LLM_MODEL", "")
        is_hf_token = hf_token.startswith("hf_")
        is_llama_model = "llama" in model.lower() or "mistral" in model.lower() or not model
        # If explicitly OpenAI base url present, try OpenAI
        base_url = os.getenv("LLM_BASE_URL", "") + os.getenv("OPENAI_BASE_URL", "")
        if "openai" in base_url or "deepseek" in base_url:
            try:
                return OpenAILikeLLMProvider(api_key=openai_key or hf_token)
            except Exception:
                pass
        if is_hf_token or is_llama_model:
            try:
                logger.info("Using HuggingFaceLLMProvider (auto-detected) model={}", model or "meta-llama/Llama-3.2-3B-Instruct")
                return HuggingFaceLLMProvider(token=hf_token)
            except Exception as exc:
                logger.warning(f"HF auto-detect failed: {exc}")

        # Try OpenAI fallback with same token (some users store openai key in LLM_API_KEY)
        if openai_key:
            try:
                return OpenAILikeLLMProvider(api_key=openai_key)
            except Exception:
                pass

    if openai_key:
        try:
            return OpenAILikeLLMProvider(api_key=openai_key)
        except Exception as exc:
            logger.warning(f"OpenAI auto-detect failed: {exc}")

    logger.warning(
        "No LLM API key found. Falling back to FakeLLMProvider. "
        "Set HF_TOKEN or LLM_API_KEY/OPENAI_API_KEY in .env for real inference."
    )
    return FakeLLMProvider()