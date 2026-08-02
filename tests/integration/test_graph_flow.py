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


def _make_parsed_paper(paper_id: str = "paper-graph-1") -> ParsedPaper:
    return ParsedPaper(
        paper_id=paper_id,
        parser_backend="test-backend",
        num_pages=4,
        full_text=(
            "We evaluate BERT on GLUE benchmark. "
            "BERT uses attention module. "
            "BERT achieves high Accuracy and F1. "
            "BERT improves Transformer."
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
                text="BERT uses attention module. BERT improves Transformer.",
                page_start=2,
                page_end=2,
            ),
        ],
        references=[],
        quality_flags=[],
    )


def test_graph_build_returns_404_when_paper_not_parsed(client) -> None:
    response = client.post("/graph/build/nonexistent-paper")
    assert response.status_code == 404


def test_graph_build_succeeds_after_parse(client, tmp_path) -> None:
    paper = _make_parsed_paper()
    save_parsed(paper)

    response = client.post(f"/graph/build/{paper.paper_id}")
    assert response.status_code == 200

    data = response.json()
    assert data["paper_id"] == paper.paper_id
    assert data["node_count"] > 0
    assert data["edge_count"] > 0


def test_graph_get_returns_404_when_not_built(client) -> None:
    response = client.get("/graph/paper-not-built")
    assert response.status_code == 404


def test_graph_get_returns_graph_after_build(client, tmp_path) -> None:
    paper = _make_parsed_paper("paper-graph-2")
    save_parsed(paper)

    build_response = client.post(f"/graph/build/{paper.paper_id}")
    assert build_response.status_code == 200

    get_response = client.get(f"/graph/{paper.paper_id}")
    assert get_response.status_code == 200

    data = get_response.json()
    assert data["paper_id"] == paper.paper_id
    assert len(data["nodes"]) > 0


def test_graph_search_returns_results(client, tmp_path) -> None:
    paper = _make_parsed_paper("paper-graph-3")
    save_parsed(paper)

    build_response = client.post(f"/graph/build/{paper.paper_id}")
    assert build_response.status_code == 200

    search_response = client.post(
        "/graph/search",
        json={
            "query": "BERT",
            "paper_id": paper.paper_id,
            "max_hops": 1,
            "max_nodes": 10,
            "include_evidence": True,
        },
    )
    assert search_response.status_code == 200

    data = search_response.json()
    assert data["query"] == "BERT"
    assert len(data["matched_nodes"]) > 0


def test_graph_search_returns_empty_for_unknown_entity(client, tmp_path) -> None:
    paper = _make_parsed_paper("paper-graph-4")
    save_parsed(paper)

    client.post(f"/graph/build/{paper.paper_id}")

    search_response = client.post(
        "/graph/search",
        json={
            "query": "xyznonexistententity",
            "paper_id": paper.paper_id,
            "max_hops": 0,
            "max_nodes": 10,
            "include_evidence": False,
        },
    )
    assert search_response.status_code == 200
    data = search_response.json()
    assert data["matched_nodes"] == []


def test_graph_subgraph_returns_results(client, tmp_path) -> None:
    paper = _make_parsed_paper("paper-graph-5")
    save_parsed(paper)

    build_response = client.post(f"/graph/build/{paper.paper_id}")
    assert build_response.status_code == 200
    build_data = build_response.json()
    assert build_data["node_count"] > 0

    get_response = client.get(f"/graph/{paper.paper_id}")
    graph_data = get_response.json()
    first_node_id = graph_data["nodes"][0]["node_id"]

    subgraph_response = client.post(
        "/graph/subgraph",
        json={
            "paper_id": paper.paper_id,
            "seed_node_ids": [first_node_id],
            "max_hops": 1,
            "max_nodes": 10,
            "include_evidence": True,
        },
    )
    assert subgraph_response.status_code == 200
    data = subgraph_response.json()
    assert data["matched_nodes"]
