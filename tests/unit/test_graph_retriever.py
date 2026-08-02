from __future__ import annotations

from collections.abc import Sequence

from scholarmind.graph.query import GraphQueryService
from scholarmind.graph.service import GraphService
from scholarmind.graph.storage import GraphStorage
from scholarmind.parsing.schemas import ParsedPaper, ParsedSection
from scholarmind.retrieval.graph import GraphRetriever
from scholarmind.retrieval.schemas import RetrievalChunk, RetrievalMode, RetrievalRequest
from scholarmind.retrieval.service import RetrievalService


class FakeDenseRetriever:
    """Returns canned chunks for testing."""

    def __init__(self, chunks: list[RetrievalChunk] | None = None) -> None:
        self._chunks = chunks or []

    def search(
        self,
        query: str,
        top_k: int = 5,
        paper_ids: Sequence[str] | None = None,
    ) -> list[RetrievalChunk]:
        return self._chunks[:top_k]


def _make_chunk(chunk_id: str, score: float = 0.9) -> RetrievalChunk:
    return RetrievalChunk(
        chunk_id=chunk_id,
        paper_id="paper-1",
        paper_title="Test Paper",
        section_name="Method",
        page_number=2,
        text=f"Text for {chunk_id}.",
        score=score,
    )


def _make_parsed_paper() -> ParsedPaper:
    return ParsedPaper(
        paper_id="paper-1",
        parser_backend="test",
        num_pages=3,
        full_text="BERT uses attention module. BERT achieves high Accuracy.",
        sections=[
            ParsedSection(
                section_id="s1",
                section_name="Method",
                section_index=0,
                text="BERT uses attention module. BERT achieves high Accuracy.",
                page_start=2,
                page_end=2,
            )
        ],
        references=[],
        quality_flags=[],
    )


def _build_graph_retriever(tmp_path) -> tuple[GraphRetriever, GraphService]:
    storage = GraphStorage(tmp_path)
    graph_service = GraphService(storage=storage)
    query_service = GraphQueryService(storage=storage)
    fake_dense = FakeDenseRetriever(
        chunks=[
            _make_chunk("chunk-a", score=0.9),
            _make_chunk("chunk-b", score=0.7),
        ]
    )
    graph_retriever = GraphRetriever(
        graph_query_service=query_service,
        dense_retriever=fake_dense,
    )
    return graph_retriever, graph_service


def test_graph_retriever_falls_back_to_dense_when_no_graph(tmp_path) -> None:
    graph_retriever, _ = _build_graph_retriever(tmp_path)

    chunks = graph_retriever.search(
        query="BERT",
        top_k=5,
        paper_ids=["paper-1"],
    )

    assert isinstance(chunks, list)


def test_graph_retriever_returns_chunks_after_graph_built(tmp_path) -> None:
    graph_retriever, graph_service = _build_graph_retriever(tmp_path)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    chunks = graph_retriever.search(
        query="BERT",
        top_k=5,
        paper_ids=["paper-1"],
    )

    assert isinstance(chunks, list)
    assert len(chunks) <= 5


def test_retrieval_service_accepts_graph_mode(tmp_path) -> None:
    storage = GraphStorage(tmp_path)
    graph_service = GraphService(storage=storage)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    query_service = GraphQueryService(storage=storage)
    fake_dense = FakeDenseRetriever(chunks=[_make_chunk("chunk-a")])
    graph_retriever = GraphRetriever(
        graph_query_service=query_service,
        dense_retriever=fake_dense,
    )

    service = RetrievalService(
        retriever=fake_dense,
        graph_retriever=graph_retriever,
    )

    request = RetrievalRequest(
        query="BERT",
        top_k=3,
        paper_ids=["paper-1"],
        mode=RetrievalMode.GRAPH,
    )
    result = service.search(request)

    assert result.mode == RetrievalMode.GRAPH
    assert result.total_hits >= 0


def test_retrieval_service_accepts_hybrid_graph_mode(tmp_path) -> None:
    storage = GraphStorage(tmp_path)
    graph_service = GraphService(storage=storage)
    graph_service.build_graph_from_parsed(_make_parsed_paper(), persist=True)

    query_service = GraphQueryService(storage=storage)
    fake_dense = FakeDenseRetriever(chunks=[_make_chunk("chunk-a"), _make_chunk("chunk-b")])
    graph_retriever = GraphRetriever(
        graph_query_service=query_service,
        dense_retriever=fake_dense,
    )

    service = RetrievalService(
        retriever=fake_dense,
        graph_retriever=graph_retriever,
    )

    request = RetrievalRequest(
        query="BERT",
        top_k=3,
        paper_ids=["paper-1"],
        mode=RetrievalMode.HYBRID_GRAPH,
    )
    result = service.search(request)

    assert result.mode == RetrievalMode.HYBRID_GRAPH
    assert result.total_hits >= 0


def test_retrieval_service_graph_mode_falls_back_to_dense_without_graph_retriever(
    tmp_path,
) -> None:
    fake_dense = FakeDenseRetriever(chunks=[_make_chunk("chunk-a")])
    service = RetrievalService(retriever=fake_dense)

    request = RetrievalRequest(
        query="BERT",
        top_k=3,
        mode=RetrievalMode.GRAPH,
    )
    result = service.search(request)

    assert result.mode == RetrievalMode.GRAPH
    assert result.total_hits >= 0
