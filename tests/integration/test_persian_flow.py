"""Integration tests for Persian explanation endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_explain_persian_returns_200(client: TestClient) -> None:
    """POST /analysis/explain-persian returns 200 with valid body."""
    response = client.post(
        "/analysis/explain-persian",
        json={
            "question": "این مقاله درباره چیست؟",
            "top_k": 3,
            "style": "summary",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "explanation" in data
    assert "citations" in data
    assert "weak_context" in data
    assert data["style"] == "summary"
    assert data["question"] == "این مقاله درباره چیست؟"


def test_explain_persian_bilingual_style(client: TestClient) -> None:
    """POST /analysis/explain-persian with bilingual style."""
    response = client.post(
        "/analysis/explain-persian",
        json={
            "question": "What is the main method?",
            "top_k": 3,
            "style": "bilingual",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["style"] == "bilingual"


def test_explain_persian_detailed_style(client: TestClient) -> None:
    """POST /analysis/explain-persian with detailed style."""
    response = client.post(
        "/analysis/explain-persian",
        json={
            "question": "توضیح دقیق بدهید",
            "top_k": 5,
            "style": "detailed",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["style"] == "detailed"


def test_explain_persian_invalid_style_returns_422(client: TestClient) -> None:
    """POST /analysis/explain-persian with bad style returns 422."""
    response = client.post(
        "/analysis/explain-persian",
        json={
            "question": "سؤال",
            "style": "invalid_style",
        },
    )

    assert response.status_code == 422


def test_explain_persian_empty_question_returns_422(client: TestClient) -> None:
    """POST /analysis/explain-persian with empty question returns 422."""
    response = client.post(
        "/analysis/explain-persian",
        json={
            "question": "",
        },
    )

    assert response.status_code == 422