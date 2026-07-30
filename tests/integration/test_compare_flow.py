"""Integration tests for structured comparison endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_compare_returns_200(client: TestClient) -> None:
    """POST /analysis/compare returns 200 with valid body."""
    response = client.post(
        "/analysis/compare",
        json={
            "paper_id_a": "paper-1",
            "paper_id_b": "paper-2",
            "aspects": ["method", "results"],
            "top_k": 3,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "paper_id_a" in data
    assert "paper_id_b" in data
    assert "aspects" in data
    assert data["paper_id_a"] == "paper-1"
    assert data["paper_id_b"] == "paper-2"


def test_compare_default_aspects(client: TestClient) -> None:
    """POST /analysis/compare uses default aspects when not provided."""
    response = client.post(
        "/analysis/compare",
        json={
            "paper_id_a": "paper-1",
            "paper_id_b": "paper-2",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "aspects" in data


def test_compare_empty_paper_id_returns_422(client: TestClient) -> None:
    """POST /analysis/compare with empty paper_id returns 422."""
    response = client.post(
        "/analysis/compare",
        json={
            "paper_id_a": "",
            "paper_id_b": "paper-2",
        },
    )

    assert response.status_code == 422


def test_compare_empty_aspects_returns_422(client: TestClient) -> None:
    """POST /analysis/compare with empty aspects list returns 422."""
    response = client.post(
        "/analysis/compare",
        json={
            "paper_id_a": "paper-1",
            "paper_id_b": "paper-2",
            "aspects": [],
        },
    )

    assert response.status_code == 422