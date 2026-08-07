"""Integration tests for the Graph UI tab."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from scholarmind.api.app import app
from scholarmind.api.routers import graph as graph_router
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.graph.schemas import (
    GraphEdge,
    GraphNode,
    GraphNodeType,
    GraphRelationType,
    PaperGraph,
)
from scholarmind.ui import routes as ui_routes


def _paper(paper_id: str, title: str = "T") -> Paper:
    return Paper(
        id=paper_id,
        source=PaperSource.UPLOAD,
        source_id=paper_id,
        title=title,
        authors=[],
        year=2024,
        abstract="",
        url_landing="",
        url_pdf=None,
        is_open_access=False,
        pdf_local_path="/tmp/" + paper_id + ".pdf",
        status=PaperStatus.DOWNLOADED,
    )


def _node(node_id: str, paper_id: str, label: str, node_type: GraphNodeType) -> GraphNode:
    return GraphNode(
        node_id=node_id,
        paper_id=paper_id,
        label=label,
        normalized_label=label.lower(),
        node_type=node_type,
        evidence=[],
    )


def _edge(
    edge_id: str,
    paper_id: str,
    src: str,
    tgt: str,
    rel: GraphRelationType,
) -> GraphEdge:
    return GraphEdge(
        edge_id=edge_id,
        paper_id=paper_id,
        source_node_id=src,
        target_node_id=tgt,
        relation_type=rel,
        evidence=[],
        confidence=1.0,
    )


class TestGraphPageRender:
    def test_get_graph_page_returns_200(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = []

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/graph")
            assert r.status_code == 200
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)

    def test_page_has_form_and_filters(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = [_paper("p1", "Attention")]

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/graph")
            html = r.text
            assert 'id="sm-graph-form"' in html
            assert 'id="sm-graph-paper"' in html
            assert 'id="sm-graph-query"' in html
            assert 'id="sm-graph-canvas"' in html
            assert 'id="sm-graph-build"' in html
            assert 'name="node_types"' in html
            assert 'name="relation_types"' in html
            for nt in ["method", "dataset", "metric", "task", "model", "component"]:
                assert 'value="' + nt + '"' in html
            for rt in [
                "uses", "evaluated_on", "measured_by", "improves",
                "compared_to", "part_of", "applied_to",
            ]:
                assert 'value="' + rt + '"' in html
            # vendored library
            assert "/ui-static/vendor/vis-network.min.js" in html
            # paper option
            assert 'value="p1"' in html
            assert "Attention" in html
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)

    def test_preselected_paper_from_query_string(self):
        fake_repo = MagicMock()
        fake_repo.list.return_value = [
            _paper("p1", "Attention"),
            _paper("p2", "BERT"),
        ]

        app.dependency_overrides[ui_routes._get_paper_repository] = lambda: fake_repo
        try:
            client = TestClient(app)
            r = client.get("/ui/graph?paper_id=p2")
            html = r.text
            assert 'value="p2"' in html
            assert "selected" in html
        finally:
            app.dependency_overrides.pop(ui_routes._get_paper_repository, None)


class TestGraphApiFlow:
    def test_get_graph_returns_paper_graph(self):
        fake = MagicMock()
        fake.get_graph.return_value = PaperGraph(
            paper_id="p1",
            nodes=[
                _node("n1", "p1", "Transformer", GraphNodeType.MODEL),
                _node("n2", "p1", "WMT14", GraphNodeType.DATASET),
            ],
            edges=[
                _edge("e1", "p1", "n1", "n2", GraphRelationType.EVALUATED_ON),
            ],
            adjacency={},
        )

        app.dependency_overrides[graph_router._get_graph_service] = lambda: fake
        try:
            client = TestClient(app)
            r = client.get("/graph/p1")
            assert r.status_code == 200
            data = r.json()
            assert data["paper_id"] == "p1"
            assert len(data["nodes"]) == 2
            assert len(data["edges"]) == 1
        finally:
            app.dependency_overrides.pop(graph_router._get_graph_service, None)

    def test_get_graph_returns_404_when_missing(self):
        fake = MagicMock()
        fake.get_graph.return_value = None

        app.dependency_overrides[graph_router._get_graph_service] = lambda: fake
        try:
            client = TestClient(app)
            r = client.get("/graph/nope")
            assert r.status_code == 404
        finally:
            app.dependency_overrides.pop(graph_router._get_graph_service, None)


class TestStaticAssetsUpdatedForGraph:
    def test_vendored_vis_network_served(self):
        client = TestClient(app)
        r = client.get("/ui-static/vendor/vis-network.min.js")
        assert r.status_code == 200
        # sanity check on file size (should be hundreds of KB)
        assert len(r.content) > 100_000

    def test_app_js_contains_graph_hook(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.js")
        assert r.status_code == 200
        assert "sm-graph-form" in r.text
        assert "vis.Network" in r.text
        assert "/graph/build/" in r.text
        assert "/graph/search" in r.text

    def test_app_css_contains_graph_canvas(self):
        client = TestClient(app)
        r = client.get("/ui-static/app.css")
        assert r.status_code == 200
        assert ".sm-graph-canvas" in r.text
