from __future__ import annotations

import pytest

from scholarmind.graph.service import GraphService
from scholarmind.graph.storage import GraphStorage
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection


def _make_parsed_paper() -> ParsedPaper:
    return ParsedPaper(
        paper_id="paper-1",
        parser_backend="test-backend",
        num_pages=3,
        full_text=(
            "We evaluate BERT on GLUE benchmark. "
            "BERT uses attention module. "
            "BERT achieves high Accuracy."
        ),
        sections=[
            ParsedSection(
                section_id="s1",
                section_name="Experiments",
                section_index=0,
                text="We evaluate BERT on GLUE benchmark. BERT achieves high Accuracy.",
                page_start=2,
                page_end=2,
            ),
            ParsedSection(
                section_id="s2",
                section_name="Method",
                section_index=1,
                text="BERT uses attention module.",
                page_start=1,
                page_end=1,
            ),
        ],
        references=[],
        quality_flags=[],
    )


def test_graph_service_builds_and_persists_graph(tmp_path) -> None:
    parsed_paper = _make_parsed_paper()
    storage = GraphStorage(tmp_path)

    service = GraphService(
        storage=storage,
        parsed_loader=lambda paper_id: parsed_paper if paper_id == "paper-1" else None,
    )

    response = service.build_graph("paper-1")
    stored_graph = service.get_graph("paper-1")

    assert response.paper_id == "paper-1"
    assert response.node_count > 0
    assert response.edge_count > 0
    assert stored_graph is not None
    assert stored_graph.paper_id == "paper-1"


def test_graph_service_raises_when_parsed_paper_is_missing(tmp_path) -> None:
    service = GraphService(
        storage=GraphStorage(tmp_path),
        parsed_loader=lambda _paper_id: None,
    )

    with pytest.raises(FileNotFoundError, match="Parsed paper not found"):
        service.build_graph("missing-paper")


def test_graph_service_can_build_without_persisting(tmp_path) -> None:
    parsed_paper = _make_parsed_paper()
    storage = GraphStorage(tmp_path)
    service = GraphService(storage=storage)

    graph = service.build_graph_from_parsed(parsed_paper, persist=False)

    assert graph.paper_id == "paper-1"
    assert storage.exists("paper-1") is False
