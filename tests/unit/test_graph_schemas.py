from __future__ import annotations

import pytest

from scholarmind.graph.schemas import (
    GraphEdge,
    GraphEvidence,
    GraphNode,
    GraphNodeType,
    GraphRelationType,
    PaperGraph,
)


def test_graph_node_normalizes_label_and_dedupes_chunk_ids() -> None:
    node = GraphNode(
        node_id="n1",
        paper_id="paper-1",
        label="  BERT  ",
        node_type=GraphNodeType.MODEL,
        evidence=[
            GraphEvidence(
                section_name="Method",
                page_number=2,
                supporting_chunk_ids=["chunk-1", "chunk-1", "chunk-2"],
                evidence_text="BERT is used.",
            )
        ],
    )

    assert node.label == "BERT"
    assert node.normalized_label == "bert"
    assert node.supporting_chunk_ids == ["chunk-1", "chunk-2"]


def test_paper_graph_builds_adjacency_and_collects_supporting_chunks() -> None:
    node_1 = GraphNode(
        node_id="n1",
        paper_id="paper-1",
        label="BERT",
        node_type=GraphNodeType.MODEL,
        evidence=[
            GraphEvidence(
                section_name="Method",
                page_number=2,
                supporting_chunk_ids=["chunk-1"],
                evidence_text="BERT is the base model.",
            )
        ],
    )
    node_2 = GraphNode(
        node_id="n2",
        paper_id="paper-1",
        label="GLUE",
        node_type=GraphNodeType.DATASET,
        evidence=[
            GraphEvidence(
                section_name="Experiments",
                page_number=4,
                supporting_chunk_ids=["chunk-2"],
                evidence_text="We evaluate on GLUE benchmark.",
            )
        ],
    )
    edge = GraphEdge(
        edge_id="e1",
        paper_id="paper-1",
        source_node_id="n1",
        target_node_id="n2",
        relation_type=GraphRelationType.EVALUATED_ON,
        evidence=[
            GraphEvidence(
                section_name="Experiments",
                page_number=4,
                supporting_chunk_ids=["chunk-3"],
                evidence_text="BERT is evaluated on GLUE.",
            )
        ],
    )

    graph = PaperGraph(
        paper_id="paper-1",
        nodes=[node_1, node_2],
        edges=[edge],
    )

    assert graph.adjacency == {
        "n1": ["n2"],
        "n2": ["n1"],
    }
    assert graph.supporting_chunk_ids == ["chunk-1", "chunk-2", "chunk-3"]


def test_paper_graph_rejects_edges_with_unknown_nodes() -> None:
    node = GraphNode(
        node_id="n1",
        paper_id="paper-1",
        label="BERT",
        node_type=GraphNodeType.MODEL,
    )
    edge = GraphEdge(
        edge_id="e1",
        paper_id="paper-1",
        source_node_id="n1",
        target_node_id="missing-node",
        relation_type=GraphRelationType.EVALUATED_ON,
    )

    with pytest.raises(ValueError, match="unknown target node"):
        PaperGraph(
            paper_id="paper-1",
            nodes=[node],
            edges=[edge],
        )
