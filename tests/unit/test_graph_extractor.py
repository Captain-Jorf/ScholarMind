from __future__ import annotations

from scholarmind.graph.extractor import HeuristicGraphExtractor
from scholarmind.graph.schemas import GraphNodeType, GraphRelationType
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection


def _make_parsed_paper() -> ParsedPaper:
    return ParsedPaper(
        paper_id="paper-1",
        parser_backend="test-backend",
        num_pages=6,
        full_text=(
            "We evaluate BERT on GLUE benchmark. "
            "BERT uses attention module. "
            "attention module is part of BERT. "
            "BERT is used for classification. "
            "BERT improves Transformer. "
            "BERT achieves high Accuracy and F1."
        ),
        sections=[
            ParsedSection(
                section_id="s1",
                section_name="Experiments",
                section_index=0,
                text="We evaluate BERT on GLUE benchmark. BERT achieves high Accuracy and F1.",
                page_start=4,
                page_end=4,
            ),
            ParsedSection(
                section_id="s2",
                section_name="Method",
                section_index=1,
                text=(
                    "BERT uses attention module. "
                    "attention module is part of BERT. "
                    "BERT is used for classification. "
                    "BERT improves Transformer."
                ),
                page_start=2,
                page_end=3,
            ),
        ],
        references=[],
        quality_flags=[],
    )


def _labels_for_type(graph, node_type: GraphNodeType) -> set[str]:
    return {node.label for node in graph.nodes if node.node_type == node_type}


def _normalized_labels_for_type(graph, node_type: GraphNodeType) -> set[str]:
    return {node.normalized_label for node in graph.nodes if node.node_type == node_type}


def test_extractor_detects_model_nodes() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    model_labels = _labels_for_type(graph, GraphNodeType.MODEL)
    assert "BERT" in model_labels
    assert "Transformer" in model_labels


def test_extractor_detects_dataset_node_containing_glue() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    dataset_normalized = _normalized_labels_for_type(graph, GraphNodeType.DATASET)
    # heuristic may produce "GLUE" or "GLUE benchmark" -- both acceptable
    assert any("glue" in label for label in dataset_normalized), (
        f"Expected a dataset containing 'glue', got: {dataset_normalized}"
    )


def test_extractor_detects_component_node() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    component_labels = _labels_for_type(graph, GraphNodeType.COMPONENT)
    assert any("attention" in label.casefold() for label in component_labels), (
        f"Expected component containing 'attention', got: {component_labels}"
    )


def test_extractor_detects_task_node() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    task_labels = _labels_for_type(graph, GraphNodeType.TASK)
    assert "Classification" in task_labels


def test_extractor_detects_metric_nodes() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    metric_labels = _labels_for_type(graph, GraphNodeType.METRIC)
    assert "Accuracy" in metric_labels
    assert "F1" in metric_labels


def test_extractor_detects_evaluated_on_relation() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    node_by_id = {node.node_id: node for node in graph.nodes}
    evaluated_on_pairs = {
        (
            node_by_id[edge.source_node_id].label,
            node_by_id[edge.target_node_id].node_type,
        )
        for edge in graph.edges
        if edge.relation_type == GraphRelationType.EVALUATED_ON
    }
    assert any(
        source == "BERT" and target_type == GraphNodeType.DATASET
        for source, target_type in evaluated_on_pairs
    ), f"Expected BERT -evaluated_on-> DATASET, got: {evaluated_on_pairs}"


def test_extractor_detects_uses_relation() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    node_by_id = {node.node_id: node for node in graph.nodes}
    uses_pairs = {
        (
            node_by_id[edge.source_node_id].label,
            node_by_id[edge.target_node_id].node_type,
        )
        for edge in graph.edges
        if edge.relation_type == GraphRelationType.USES
    }
    assert any(
        source == "BERT" and target_type == GraphNodeType.COMPONENT
        for source, target_type in uses_pairs
    ), f"Expected BERT -uses-> COMPONENT, got: {uses_pairs}"


def test_extractor_detects_improves_relation() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    node_by_id = {node.node_id: node for node in graph.nodes}
    improves_pairs = {
        (
            node_by_id[edge.source_node_id].label,
            node_by_id[edge.target_node_id].label,
        )
        for edge in graph.edges
        if edge.relation_type == GraphRelationType.IMPROVES
    }
    assert ("BERT", "Transformer") in improves_pairs, (
        f"Expected BERT -improves-> Transformer, got: {improves_pairs}"
    )


def test_extractor_detects_measured_by_relation() -> None:
    extractor = HeuristicGraphExtractor()
    graph = extractor.extract(_make_parsed_paper())
    node_by_id = {node.node_id: node for node in graph.nodes}
    measured_pairs = {
        (
            node_by_id[edge.source_node_id].label,
            node_by_id[edge.target_node_id].label,
        )
        for edge in graph.edges
        if edge.relation_type == GraphRelationType.MEASURED_BY
    }
    assert ("BERT", "Accuracy") in measured_pairs
    assert ("BERT", "F1") in measured_pairs


def test_extractor_falls_back_to_full_text_when_sections_are_missing() -> None:
    extractor = HeuristicGraphExtractor()
    parsed_paper = ParsedPaper(
        paper_id="paper-2",
        parser_backend="test-backend",
        num_pages=1,
        full_text="We evaluate BERT on GLUE benchmark.",
        pages=[],
        sections=[],
        references=[],
        quality_flags=[],
    )

    graph = extractor.extract(parsed_paper)

    model_labels = _labels_for_type(graph, GraphNodeType.MODEL)
    assert "BERT" in model_labels

    dataset_normalized = _normalized_labels_for_type(graph, GraphNodeType.DATASET)
    assert any("glue" in label for label in dataset_normalized), (
        f"Expected dataset containing 'glue', got: {dataset_normalized}"
    )
