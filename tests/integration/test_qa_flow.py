"""Integration test for the QA endpoint flow."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from scholarmind.indexing.schemas import Chunk


@pytest.fixture
def _indexed_data(client: TestClient):
    """Pre-index some chunks into Qdrant so retrieval has data."""
    from scholarmind.api.dependencies import get_embedder, get_qdrant_store

    embedder = get_embedder()
    store = get_qdrant_store()

    chunks = [
        Chunk(
            chunk_id="qa-c1",
            paper_id="qa-paper-1",
            section_name="introduction",
            section_index=0,
            page_number=1,
            text="Transformers use multi-head self-attention for sequence modeling.",
            metadata={"paper_title": "QA Test Paper"},
        ),
        Chunk(
            chunk_id="qa-c2",
            paper_id="qa-paper-1",
            section_name="results",
            section_index=1,
            page_number=5,
            text="We evaluate on GLUE benchmark and achieve state-of-the-art.",
            metadata={"paper_title": "QA Test Paper"},
        ),
    ]
    vectors = embedder.encode([c.text for c in chunks])
    store.upsert(chunks=chunks, vectors=vectors)


@pytest.mark.usefixtures("_indexed_data")
def test_qa_endpoint_returns_answer(client: TestClient):
    """POST /analysis/qa returns grounded answer."""
    response = client.post(
        "/analysis/qa",
        json={"question": "What architecture is used?", "top_k": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "citations" in data
    assert "question" in data
    assert data["question"] == "What architecture is used?"


@pytest.mark.usefixtures("_indexed_data")
def test_qa_endpoint_with_paper_filter(client: TestClient):
    """POST /analysis/qa with paper_ids filter works."""
    response = client.post(
        "/analysis/qa",
        json={
            "question": "What are the results?",
            "top_k": 5,
            "paper_ids": ["qa-paper-1"],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["answer"]


def test_qa_endpoint_empty_index(client: TestClient):
    """POST /analysis/qa on empty index returns weak context."""
    response = client.post(
        "/analysis/qa",
        json={"question": "What is this about?", "top_k": 5},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["weak_context"] is True