from __future__ import annotations

from scholarmind.graph.schemas import (
    GraphEdge,
    GraphNode,
    GraphNodeType,
    GraphRelationType,
    PaperGraph,
)
from scholarmind.graph.storage import GraphStorage


def _make_graph() -> PaperGraph:
    return PaperGraph(
        paper_id="paper-1",
        nodes=[
            GraphNode(
                node_id="n1",
                paper_id="paper-1",
                label="BERT",
                node_type=GraphNodeType.MODEL,
            ),
            GraphNode(
                node_id="n2",
                paper_id="paper-1",
                label="GLUE",
                node_type=GraphNodeType.DATASET,
            ),
        ],
        edges=[
            GraphEdge(
                edge_id="e1",
                paper_id="paper-1",
                source_node_id="n1",
                target_node_id="n2",
                relation_type=GraphRelationType.EVALUATED_ON,
            )
        ],
    )


def test_graph_storage_save_and_load_roundtrip(tmp_path) -> None:
    storage = GraphStorage(tmp_path)
    graph = _make_graph()

    path = storage.save(graph)
    loaded = storage.load("paper-1")

    assert path.exists()
    assert loaded is not None
    assert loaded.paper_id == "paper-1"
    assert loaded.node_count == 2
    assert loaded.edge_count == 1
    assert loaded.adjacency == {"n1": ["n2"], "n2": ["n1"]}


def test_graph_storage_exists_list_and_delete(tmp_path) -> None:
    storage = GraphStorage(tmp_path)
    graph = _make_graph()

    assert storage.exists("paper-1") is False

    storage.save(graph)

    assert storage.exists("paper-1") is True
    assert storage.list_paper_ids() == ["paper-1"]

    assert storage.delete("paper-1") is True
    assert storage.exists("paper-1") is False
    assert storage.delete("paper-1") is False
