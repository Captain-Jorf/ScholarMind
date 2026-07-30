"""Unit tests for code generation service."""

from __future__ import annotations

from types import SimpleNamespace

from scholarmind.analysis.llm_provider import BaseLLMProvider
from scholarmind.codegen.service import (
    CODEGEN_WEAK_CONTEXT_RESPONSE,
    CodeGenerationService,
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
    paper_id: str = "paper-1",
    section_name: str = "method",
    score: float = 0.9,
    text: str = "The model uses multi-head attention with 8 heads.",
    page_number: int = 3,
) -> SimpleNamespace:
    return SimpleNamespace(
        chunk_id="chunk-1",
        paper_id=paper_id,
        paper_title="TestPaper",
        section_name=section_name,
        page_number=page_number,
        text=text,
        score=score,
    )


def test_generate_returns_weak_for_empty_chunks() -> None:
    llm = RecordingLLMProvider("unused")
    service = CodeGenerationService(llm)

    response = service.generate(paper_id="p1", chunks=[])

    assert response.weak_context is True
    assert response.code == CODEGEN_WEAK_CONTEXT_RESPONSE
    assert response.citations == []
    assert llm.calls == []


def test_generate_returns_weak_below_threshold() -> None:
    llm = RecordingLLMProvider("unused")
    service = CodeGenerationService(llm)

    response = service.generate(
        paper_id="p1",
        chunks=[_make_chunk(score=0.1)],
        weak_threshold=0.3,
    )

    assert response.weak_context is True
    assert response.code == CODEGEN_WEAK_CONTEXT_RESPONSE
    assert llm.calls == []


def test_generate_calls_llm_and_returns_code() -> None:
    code_response = "class MultiHeadAttention:\n    # TODO: implement\n    pass"
    llm = RecordingLLMProvider(code_response)
    service = CodeGenerationService(llm)

    response = service.generate(
        paper_id="p1",
        chunks=[_make_chunk(score=0.9)],
        style="skeleton",
        instruction="Implement the attention module.",
    )

    assert response.paper_id == "p1"
    assert response.style == "skeleton"
    assert response.language == "python"
    assert response.weak_context is False
    assert "MultiHeadAttention" in response.code
    assert len(response.citations) == 1
    assert response.citations[0].paper_title == "TestPaper"

    assert len(llm.calls) == 1
    assert "Style: skeleton" in llm.calls[0]["user_prompt"]
    assert "Implement the attention module." in llm.calls[0]["user_prompt"]


def test_generate_filters_method_sections() -> None:
    llm = RecordingLLMProvider("# generated code")
    service = CodeGenerationService(llm)

    chunks = [
        _make_chunk(section_name="introduction", score=0.95, text="Background info."),
        _make_chunk(section_name="method", score=0.85, text="Algorithm details."),
        _make_chunk(section_name="results", score=0.90, text="Accuracy table."),
    ]

    response = service.generate(paper_id="p1", chunks=chunks)

    assert response.weak_context is False
    assert len(response.citations) == 1
    assert response.citations[0].section_name == "method"


def test_generate_keeps_all_chunks_when_no_method_sections() -> None:
    llm = RecordingLLMProvider("# generated code")
    service = CodeGenerationService(llm)

    chunks = [
        _make_chunk(section_name="introduction", score=0.9, text="Some approach."),
        _make_chunk(section_name="results", score=0.85, text="Some results."),
    ]

    response = service.generate(paper_id="p1", chunks=chunks)

    assert response.weak_context is False
    assert len(response.citations) == 2


def test_generate_no_filter_when_disabled() -> None:
    llm = RecordingLLMProvider("# generated code")
    service = CodeGenerationService(llm)

    chunks = [
        _make_chunk(section_name="introduction", score=0.9),
        _make_chunk(section_name="method", score=0.85),
    ]

    response = service.generate(
        paper_id="p1",
        chunks=chunks,
        filter_method_sections=False,
    )

    assert response.weak_context is False
    assert len(response.citations) == 2


def test_generate_uses_env_threshold(monkeypatch) -> None:
    monkeypatch.setenv("WEAK_CONTEXT_THRESHOLD", "0.95")
    llm = RecordingLLMProvider("unused")
    service = CodeGenerationService(llm)

    response = service.generate(
        paper_id="p1",
        chunks=[_make_chunk(score=0.9)],
    )

    assert response.weak_context is True
    assert llm.calls == []


def test_generate_default_instruction_used_when_none() -> None:
    llm = RecordingLLMProvider("# code")
    service = CodeGenerationService(llm)

    service.generate(paper_id="p1", chunks=[_make_chunk(score=0.9)])

    assert len(llm.calls) == 1
    assert "Generate code for the method described" in llm.calls[0]["user_prompt"]


def test_generate_pseudocode_style() -> None:
    llm = RecordingLLMProvider("# step 1: initialize\n# step 2: forward pass")
    service = CodeGenerationService(llm)

    response = service.generate(
        paper_id="p1",
        chunks=[_make_chunk(score=0.9)],
        style="pseudocode",
    )

    assert response.style == "pseudocode"
    assert response.weak_context is False
    assert len(llm.calls) == 1
    assert "Style: pseudocode" in llm.calls[0]["user_prompt"]