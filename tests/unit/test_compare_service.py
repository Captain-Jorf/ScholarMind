"""Unit tests for structured comparison service."""

from __future__ import annotations

import json
from types import SimpleNamespace

from scholarmind.analysis.compare import (
    COMPARE_WEAK_CONTEXT_RESPONSE,
    CompareService,
)
from scholarmind.analysis.llm_provider import BaseLLMProvider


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
    paper_id: str = "paper-1",
    paper_title: str = "PaperA",
    section_name: str = "method",
    score: float = 0.9,
    text: str = "This paper proposes a transformer-based approach.",
    page_number: int = 1,
) -> SimpleNamespace:
    return SimpleNamespace(
        chunk_id="chunk-1",
        paper_id=paper_id,
        paper_title=paper_title,
        section_name=section_name,
        page_number=page_number,
        text=text,
        score=score,
    )


def test_compare_both_weak_returns_all_weak_aspects() -> None:
    llm = RecordingLLMProvider("unused")
    service = CompareService(llm)

    response = service.compare(
        paper_id_a="p1",
        paper_id_b="p2",
        chunks_a=[],
        chunks_b=[],
        aspects=["method", "results"],
    )

    assert len(response.aspects) == 2
    for asp in response.aspects:
        assert asp.weak_a is True
        assert asp.weak_b is True
        assert asp.summary_a == COMPARE_WEAK_CONTEXT_RESPONSE
        assert asp.citations_a == []
    assert llm.calls == []


def test_compare_one_side_weak_still_calls_llm() -> None:
    valid_json = json.dumps({
        "aspects": [
            {
                "aspect": "method",
                "summary_a": "Uses attention mechanism.",
                "summary_b": "Insufficient context.",
                "differences": "Paper B lacks detail.",
            }
        ]
    })
    llm = RecordingLLMProvider(valid_json)
    service = CompareService(llm)

    response = service.compare(
        paper_id_a="p1",
        paper_id_b="p2",
        chunks_a=[_make_chunk(paper_id="p1", score=0.8)],
        chunks_b=[_make_chunk(paper_id="p2", score=0.1)],
        aspects=["method"],
        weak_threshold=0.3,
    )

    assert len(response.aspects) == 1
    assert response.aspects[0].weak_a is False
    assert response.aspects[0].weak_b is True
    assert len(llm.calls) == 1


def test_compare_valid_json_response_parsed_correctly() -> None:
    valid_json = json.dumps({
        "aspects": [
            {
                "aspect": "method",
                "summary_a": "Transformer-based approach.",
                "summary_b": "CNN-based approach.",
                "differences": "Transformer vs CNN.",
            },
            {
                "aspect": "results",
                "summary_a": "90% accuracy.",
                "summary_b": "85% accuracy.",
                "differences": "Paper A outperforms.",
            },
        ]
    })
    llm = RecordingLLMProvider(valid_json)
    service = CompareService(llm)

    response = service.compare(
        paper_id_a="p1",
        paper_id_b="p2",
        chunks_a=[_make_chunk(paper_id="p1", score=0.9)],
        chunks_b=[_make_chunk(paper_id="p2", score=0.8)],
        aspects=["method", "results"],
    )

    assert response.paper_id_a == "p1"
    assert response.paper_id_b == "p2"
    assert len(response.aspects) == 2
    assert response.aspects[0].aspect == "method"
    assert response.aspects[0].summary_a == "Transformer-based approach."
    assert response.aspects[1].aspect == "results"
    assert response.aspects[1].differences == "Paper A outperforms."
    assert len(response.aspects[0].citations_a) == 1


def test_compare_invalid_json_falls_back_to_raw() -> None:
    llm = RecordingLLMProvider("not valid json at all")
    service = CompareService(llm)

    response = service.compare(
        paper_id_a="p1",
        paper_id_b="p2",
        chunks_a=[_make_chunk(paper_id="p1", score=0.9)],
        chunks_b=[_make_chunk(paper_id="p2", score=0.8)],
        aspects=["method", "results"],
    )

    assert len(response.aspects) == 1
    assert response.aspects[0].aspect == "method"
    assert "not valid json at all" in response.aspects[0].differences


def test_compare_uses_env_threshold(monkeypatch) -> None:
    monkeypatch.setenv("WEAK_CONTEXT_THRESHOLD", "0.95")
    llm = RecordingLLMProvider("unused")
    service = CompareService(llm)

    response = service.compare(
        paper_id_a="p1",
        paper_id_b="p2",
        chunks_a=[_make_chunk(paper_id="p1", score=0.9)],
        chunks_b=[_make_chunk(paper_id="p2", score=0.9)],
        aspects=["method"],
    )

    assert len(response.aspects) == 1
    assert response.aspects[0].weak_a is True
    assert response.aspects[0].weak_b is True
    assert llm.calls == []


def test_compare_prompt_contains_aspects_and_paper_ids() -> None:
    valid_json = json.dumps({
        "aspects": [{"aspect": "method", "summary_a": "", "summary_b": "", "differences": ""}]
    })
    llm = RecordingLLMProvider(valid_json)
    service = CompareService(llm)

    service.compare(
        paper_id_a="paper-alpha",
        paper_id_b="paper-beta",
        chunks_a=[_make_chunk(paper_id="paper-alpha", score=0.9)],
        chunks_b=[_make_chunk(paper_id="paper-beta", score=0.9)],
        aspects=["method", "contribution"],
    )

    assert len(llm.calls) == 1
    user_prompt = str(llm.calls[0]["user_prompt"])
    assert "method, contribution" in user_prompt
    assert "paper-alpha" in user_prompt
    assert "paper-beta" in user_prompt