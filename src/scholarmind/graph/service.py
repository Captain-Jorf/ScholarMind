from __future__ import annotations

from collections.abc import Callable

from scholarmind.graph.extractor import HeuristicGraphExtractor
from scholarmind.graph.schemas import GraphBuildResponse, PaperGraph
from scholarmind.graph.storage import GraphStorage
from scholarmind.parsing.schemas import ParsedPaper
from scholarmind.parsing.storage import load_parsed


class GraphService:
    def __init__(
        self,
        extractor: HeuristicGraphExtractor | None = None,
        storage: GraphStorage | None = None,
        parsed_loader: Callable[[str], ParsedPaper | None] | None = None,
    ) -> None:
        self._extractor = extractor or HeuristicGraphExtractor()
        self._storage = storage or GraphStorage()
        self._parsed_loader = parsed_loader or load_parsed

    def build_graph(self, paper_id: str) -> GraphBuildResponse:
        parsed_paper = self._parsed_loader(paper_id)
        if parsed_paper is None:
            raise FileNotFoundError(f"Parsed paper not found: {paper_id}")

        graph = self.build_graph_from_parsed(parsed_paper, persist=True)
        return GraphBuildResponse(
            paper_id=graph.paper_id,
            node_count=graph.node_count,
            edge_count=graph.edge_count,
            supporting_chunk_ids=graph.supporting_chunk_ids,
        )

    def build_graph_from_parsed(
        self,
        parsed_paper: ParsedPaper,
        persist: bool = True,
    ) -> PaperGraph:
        graph = self._extractor.extract(parsed_paper)
        if persist:
            self._storage.save(graph)
        return graph

    def get_graph(self, paper_id: str) -> PaperGraph | None:
        return self._storage.load(paper_id)

    def delete_graph(self, paper_id: str) -> bool:
        return self._storage.delete(paper_id)

    def list_graphs(self) -> list[str]:
        return self._storage.list_paper_ids()
