"""Integration tests for code generation endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_generate_code_returns_200(client: TestClient) -> None:
    """POST /analysis/generate-code returns 200 with valid body."""
    response = client.post(
        "/analysis/generate-code",
        json={
            "paper_id": "paper-1",
            "style": "skeleton",
            "top_k": 3,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "code" in data
    assert "citations" in data
    assert "weak_context" in data
    assert data["paper_id"] == "paper-1"
    assert data["style"] == "skeleton"
    assert data["language"] == "python"


def test_generate_code_with_instruction(client: TestClient) -> None:
    """POST /analysis/generate-code with instruction field."""
    response = client.post(
        "/analysis/generate-code",
        json={
            "paper_id": "paper-1",
            "instruction": "Implement the attention module.",
            "style": "runnable",
            "top_k": 5,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["style"] == "runnable"


def test_generate_code_pseudocode_style(client: TestClient) -> None:
    """POST /analysis/generate-code with pseudocode style."""
    response = client.post(
        "/analysis/generate-code",
        json={
            "paper_id": "paper-1",
            "style": "pseudocode",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["style"] == "pseudocode"


def test_generate_code_empty_paper_id_returns_422(client: TestClient) -> None:
    """POST /analysis/generate-code with empty paper_id returns 422."""
    response = client.post(
        "/analysis/generate-code",
        json={
            "paper_id": "",
        },
    )

    assert response.status_code == 422


def test_generate_code_invalid_style_returns_422(client: TestClient) -> None:
    """POST /analysis/generate-code with invalid style returns 422."""
    response = client.post(
        "/analysis/generate-code",
        json={
            "paper_id": "paper-1",
            "style": "cpp_style",
        },
    )

    assert response.status_code == 422