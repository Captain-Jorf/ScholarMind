"""Unit tests for Persian explanation service."""

from __future__ import annotations

from types import SimpleNamespace

from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.persian.service import (
    PERSIAN_WEAK_CONTEXT_RESPONSE,
    PersianExplanationService,
)


class RecordingLLMProvider(BaseLLMProvider):
    """LLM test double that records prompts and returns a fixed response."""

    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[dict[str, object]] = []

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> str:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
        )
        return self.response


def _make_chunk(
    *,
    score: float = 0.9,
    text: str = "This method uses attention for sequence modeling.",
) -> SimpleNamespace:
    return SimpleNamespace(
        chunk_id="chunk-1",
        paper_id="paper-1",
        paper_title="TestPaper",
        section_name="introduction",
        page_number=1,
        text=text,
        score=score,
    )


def test_explain_returns_weak_response_for_empty_chunks() -> None:
    llm = RecordingLLMProvider("unused")
    service = PersianExplanationService(llm)

    response = service.explain(
        question="این مقاله چه می‌گوید؟",
        chunks=[],
    )

    assert response.weak_context is True
    assert response.explanation == PERSIAN_WEAK_CONTEXT_RESPONSE
    assert response.citations == []
    assert llm.calls == []


def test_explain_returns_weak_response_below_threshold() -> None:
    llm = RecordingLLMProvider("unused")
    service = PersianExplanationService(llm)

    response = service.explain(
        question="روش چیست؟",
        chunks=[_make_chunk(score=0.1)],
        weak_threshold=0.3,
    )

    assert response.weak_context is True
    assert response.explanation == PERSIAN_WEAK_CONTEXT_RESPONSE
    assert response.citations == []
    assert llm.calls == []


def test_explain_uses_env_threshold_when_arg_is_none(monkeypatch) -> None:
    monkeypatch.setenv("WEAK_CONTEXT_THRESHOLD", "0.95")
    llm = RecordingLLMProvider("unused")
    service = PersianExplanationService(llm)

    response = service.explain(
        question="روش چیست؟",
        chunks=[_make_chunk(score=0.9)],
    )

    assert response.weak_context is True
    assert response.explanation == PERSIAN_WEAK_CONTEXT_RESPONSE
    assert llm.calls == []


def test_explain_calls_llm_and_returns_grounded_response() -> None:
    llm = RecordingLLMProvider(
        "این یک توضیح فارسی است [TestPaper, introduction, p.1]"
    )
    service = PersianExplanationService(llm)

    response = service.explain(
        question="ایده اصلی چیست؟",
        chunks=[_make_chunk(score=0.8)],
        style="bilingual",
        max_tokens=700,
        temperature=0.1,
    )

    assert response.question == "ایده اصلی چیست؟"
    assert response.style == "bilingual"
    assert response.weak_context is False
    assert response.explanation == "این یک توضیح فارسی است [TestPaper, introduction, p.1]"
    assert len(response.citations) == 1
    assert response.citations[0].paper_title == "TestPaper"
    assert response.citations[0].section_name == "introduction"
    assert response.citations[0].page_number == 1

    assert len(llm.calls) == 1
    # New prompts are Persian-heavy but must still contain Persian hint
    assert "Persian" in llm.calls[0]["system_prompt"] or "فارسی" in llm.calls[0]["system_prompt"]
    assert "bilingual" in llm.calls[0]["user_prompt"].lower()
    # Should contain technical terms hint (English kept) or Persian guidance
    assert "فارسی" in llm.calls[0]["user_prompt"] or "Persian" in llm.calls[0]["user_prompt"] or "technical terms" in llm.calls[0]["user_prompt"].lower() or "تخصصی" in llm.calls[0]["user_prompt"]
    assert "ایده اصلی چیست؟" in llm.calls[0]["user_prompt"]
    assert llm.calls[0]["max_tokens"] == 700
    assert llm.calls[0]["temperature"] == 0.1