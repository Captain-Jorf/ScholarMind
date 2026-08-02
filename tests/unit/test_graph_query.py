from __future__ import annotations

from scholarmind.graph.query import GraphQueryService
from scholarmind.graph.schemas import (
    GraphNodeType,
    GraphRelationType,
    GraphSearchRequest,
    GraphSubgraphRequest,
)
from scholarmind.graph.service import GraphService
from scholarmind.graph.storage import GraphStorage
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection


def _make_parsed_paper(paper_id: str = "paper-1") -> ParsedPaper:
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


def _build_service(tmp_path) -> tuple[GraphQueryService, GraphService]:
    storage = GraphStorage(tmp_path)
    service = GraphService(storage=storage)
    query_service = GraphQueryService(storage=storage)
    return query_service, service


def test_graph_search_finds_bert_node(tmp_path) -> None:
    query_service, graph_service = _build_service(tmp_path)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    request = GraphSearchRequest(query="BERT", paper_id="paper-1")
    response = query_service.search(request)

    assert response.matched_nodes
    assert any(node.label == "BERT" for node in response.matched_nodes)


def test_graph_search_returns_empty_for_unknown_paper(tmp_path) -> None:
    query_service, _ = _build_service(tmp_path)

    request = GraphSearchRequest(query="BERT", paper_id="missing-paper")
    response = query_service.search(request)

    assert response.matched_nodes == []
    assert response.edges == []
    assert response.subgraph is None


def test_graph_search_expands_neighbors(tmp_path) -> None:
    query_service, graph_service = _build_service(tmp_path)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    request = GraphSearchRequest(
        query="BERT",
        paper_id="paper-1",
        max_hops=1,
    )
    response = query_service.search(request)

    subgraph_nodes = response.subgraph.nodes if response.subgraph else []
    all_node_types = {
        node.node_type for node in (response.matched_nodes + subgraph_nodes)
    }
    assert GraphNodeType.MODEL in all_node_types


def test_graph_search_filters_by_node_type(tmp_path) -> None:
    query_service, graph_service = _build_service(tmp_path)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    request = GraphSearchRequest(
        query="BERT",
        paper_id="paper-1",
        node_types=[GraphNodeType.MODEL],
    )
    response = query_service.search(request)

    for node in response.matched_nodes:
        assert node.node_type == GraphNodeType.MODEL


def test_graph_search_strips_evidence_when_disabled(tmp_path) -> None:
    query_service, graph_service = _build_service(tmp_path)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    request = GraphSearchRequest(
        query="BERT",
        paper_id="paper-1",
        include_evidence=False,
    )
    response = query_service.search(request)

    for node in response.matched_nodes:
        assert node.evidence == []


def test_get_subgraph_returns_seed_and_neighbors(tmp_path) -> None:
    query_service, graph_service = _build_service(tmp_path)
    graph = graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    bert_node = next(
        (node for node in graph.nodes if node.label == "BERT"),
        None,
    )
    assert bert_node is not None

    request = GraphSubgraphRequest(
        paper_id="paper-1",
        seed_node_ids=[bert_node.node_id],
        max_hops=1,
    )
    response = query_service.get_subgraph(request)

    assert response.subgraph is not None
    assert response.subgraph.node_count >= 1


def test_get_nodes_by_type(tmp_path) -> None:
    query_service, graph_service = _build_service(tmp_path)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    model_nodes = query_service.get_nodes_by_type("paper-1", GraphNodeType.MODEL)
    assert model_nodes
    assert all(node.node_type == GraphNodeType.MODEL for node in model_nodes)


def test_get_edges_by_relation(tmp_path) -> None:
    query_service, graph_service = _build_service(tmp_path)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    edges = query_service.get_edges_by_relation("paper-1", GraphRelationType.MEASURED_BY)
    assert edges
    assert all(edge.relation_type == GraphRelationType.MEASURED_BY for edge in edges)


def test_get_paper_graph_returns_none_for_missing(tmp_path) -> None:
    query_service, _ = _build_service(tmp_path)
    result = query_service.get_paper_graph("not-built")
    assert result is None

