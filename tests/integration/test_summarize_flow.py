"""Integration test for summarization endpoint flow."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from scholarmind.indexing.schemas import Chunk


@pytest.fixture
def _indexed_data(client: TestClient):
    """Pre-index chunks for summarization tests."""
    from scholarmind.api.dependencies import get_embedder, get_qdrant_store

    embedder = get_embedder()
    store = get_qdrant_store()

    chunks = [
        Chunk(
            chunk_id="sum-c1",
            paper_id="sum-paper-1",
            section_name="introduction",
            section_index=0,
            page_number=1,
            text="We introduce a novel approach to document summarization using transformers.",
            metadata={"paper_title": "Summary Test Paper"},
        ),
        Chunk(
            chunk_id="sum-c2",
            paper_id="sum-paper-1",
            section_name="results",
            section_index=1,
            page_number=4,
            text="Our method achieves 45.2 ROUGE-L on the CNN/DailyMail dataset.",
            metadata={"paper_title": "Summary Test Paper"},
        ),
        Chunk(
            chunk_id="sum-c3",
            paper_id="sum-paper-1",
            section_name="method",
            section_index=2,
            page_number=2,
            text="The encoder uses 6 transformer layers with 512 hidden dimensions.",
            metadata={"paper_title": "Summary Test Paper"},
        ),
    ]
    vectors = embedder.encode([c.text for c in chunks])
    store.upsert(chunks=chunks, vectors=vectors)


@pytest.mark.usefixtures("_indexed_data")
def test_summarize_endpoint_returns_summary(client: TestClient):
    """POST /analysis/summarize returns summary with citations."""
    response = client.post(
        "/analysis/summarize",
        json={"top_k": 10},
    )
    assert response.status_code == 200
    data = response.json()
    assert "summary" in data
    assert "citations" in data


@pytest.mark.usefixtures("_indexed_data")
def test_summarize_with_paper_filter(client: TestClient):
    """POST /analysis/summarize with paper_ids works."""
    response = client.post(
        "/analysis/summarize",
        json={"paper_ids": ["sum-paper-1"], "top_k": 10},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["summary"]


@pytest.mark.usefixtures("_indexed_data")
def test_summarize_section_endpoint(client: TestClient):
    """POST /analysis/summarize-section returns section summary."""
    response = client.post(
        "/analysis/summarize-section",
        json={
            "paper_id": "sum-paper-1",
            "section_name": "method",
            "top_k": 5,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "summary" in data


def test_summarize_empty_index(client: TestClient):
    """POST /analysis/summarize on empty index returns weak context."""
    response = client.post(
        "/analysis/summarize",
        json={"top_k": 10},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["weak_context"] is True