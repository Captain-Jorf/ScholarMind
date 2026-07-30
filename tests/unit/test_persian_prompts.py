"""Unit tests for Persian prompt templates."""

from __future__ import annotations

from scholarmind.persian.prompts import (
    PERSIAN_STYLE_GUIDANCE,
    PERSIAN_SYSTEM,
    PERSIAN_USER,
)


def test_persian_style_guidance_has_expected_keys() -> None:
    assert set(PERSIAN_STYLE_GUIDANCE) == {
        "summary",
        "detailed",
        "bilingual",
    }


def test_persian_system_mentions_citation_preservation() -> None:
    assert "Answer in Persian (Farsi)." in PERSIAN_SYSTEM
    assert "Keep citation markers exactly as they appear in the context" in PERSIAN_SYSTEM
    assert "Do not translate paper titles, section names, or citation markers." in PERSIAN_SYSTEM


def test_persian_user_template_formats_expected_fields() -> None:
    prompt = PERSIAN_USER.format(
        style="summary",
        style_guidance=PERSIAN_STYLE_GUIDANCE["summary"],
        context="[TestPaper, introduction, p.1]\nContext text",
        question="سؤال تستی",
    )

    assert "Style: summary" in prompt
    assert "Context text" in prompt
    assert "Question: سؤال تستی" in prompt
    assert "Answer in Persian with grounded citations:" in prompt