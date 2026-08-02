from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from scholarmind.api.app import create_app
from scholarmind.api.dependencies import reset_dependencies_for_tests, use_fake_embedder
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection
from scholarmind.parsing.storage import save_parsed


@pytest.fixture()
def client(tmp_path, monkeypatch):
    use_fake_embedder(True)
    reset_dependencies_for_tests()

    monkeypatch.setenv("SCHOLARMIND_DATA_DIR", str(tmp_path))

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    use_fake_embedder(False)
    reset_dependencies_for_tests()


def _make_parsed_paper(paper_id: str = "paper-retrieval-1") -> ParsedPaper:
    return ParsedPaper(
        paper_id=paper_id,
        parser_backend="test-backend",
        num_pages=4,
        full_text=(
            "We evaluate BERT on GLUE benchmark. "
            "BERT uses attention module. "
            "BERT achieves high Accuracy and F1."
        ),
        sections=[
            ParsedSection(
                section_id="s1",
                section_name="Experiments",
                section_index=0,
                text="We evaluate BERT on GLUE benchmark. BERT achieves high Accuracy and F1.",
                page_start=3,
                page_end=3,
            ),
            ParsedSection(
                section_id="s2",
                section_name="Method",
                section_index=1,
                text="BERT uses attention module.",
                page_start=2,
                page_end=2,
            ),
        ],
        references=[],
        quality_flags=[],
    )


def test_retrieval_graph_mode_returns_200(client, tmp_path) -> None:
    paper = _make_parsed_paper()
    save_parsed(paper)
    client.post(f"/graph/build/{paper.paper_id}")

    response = client.post(
        "/retrieval/search",
        json={
            "query": "BERT attention",
            "top_k": 3,
            "paper_ids": [paper.paper_id],
            "mode": "graph",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "graph"
    assert "chunks" in data


def test_retrieval_hybrid_graph_mode_returns_200(client, tmp_path) -> None:
    paper = _make_parsed_paper("paper-retrieval-2")
    save_parsed(paper)
    client.post(f"/graph/build/{paper.paper_id}")

    response = client.post(
        "/retrieval/search",
        json={
            "query": "BERT attention",
            "top_k": 3,
            "paper_ids": [paper.paper_id],
            "mode": "hybrid_graph",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "hybrid_graph"
    assert "chunks" in data


def test_retrieval_dense_mode_still_works(client) -> None:
    response = client.post(
        "/retrieval/search",
        json={
            "query": "attention mechanism",
            "top_k": 3,
            "mode": "dense",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "dense"


def test_retrieval_hybrid_mode_still_works(client) -> None:
    response = client.post(
        "/retrieval/search",
        json={
            "query": "attention mechanism",
            "top_k": 3,
            "mode": "hybrid",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "hybrid"
