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
    # Must mention Persian and citation preservation
    assert "Persian" in PERSIAN_SYSTEM or "فارسی" in PERSIAN_SYSTEM
    assert "citation markers" in PERSIAN_SYSTEM.lower() or "استناد" in PERSIAN_SYSTEM
    # Must mention not translating titles/markers -> check for paper titles or citation markers
    assert "paper titles" in PERSIAN_SYSTEM.lower() or "citation markers" in PERSIAN_SYSTEM.lower()


def test_persian_user_template_formats_expected_fields() -> None:
    prompt = PERSIAN_USER.format(
        style="summary",
        style_guidance=PERSIAN_STYLE_GUIDANCE["summary"],
        context="[TestPaper, introduction, p.1]\nContext text",
        question="سؤال تستی",
    )

    # New template uses Persian labels but must still include values
    assert "summary" in prompt
    assert "Context text" in prompt
    assert "سؤال تستی" in prompt
    # Should contain Persian instruction for answer
    assert "فارسی" in prompt or "Persian" in prompt