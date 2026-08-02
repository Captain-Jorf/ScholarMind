from __future__ import annotations

from collections.abc import Sequence

from scholarmind.graph.query import GraphQueryService
from scholarmind.graph.schemas import GraphSearchRequest
from scholarmind.retrieval.schemas import RetrievalChunk


class GraphRetriever:
    """
    Retriever that uses graph entity matching to find relevant chunks.

    Strategy:
    1. Query the graph for matching nodes (entity search).
    2. Collect supporting_chunk_ids from matched nodes and their neighbors.
    3. If chunk ids are available, delegate to dense retriever filtered by those ids.
    4. If no chunk ids, fall back to label-based dense query.
    """

    def __init__(
        self,
        graph_query_service: GraphQueryService,
        dense_retriever,
        max_graph_hops: int = 1,
        max_graph_nodes: int = 10,
    ) -> None:
        self._graph = graph_query_service
        self._dense = dense_retriever
        self._max_hops = max_graph_hops
        self._max_nodes = max_graph_nodes

    def search(
        self,
        query: str,
        top_k: int = 5,
        paper_ids: Sequence[str] | None = None,
    ) -> list[RetrievalChunk]:
        paper_id = paper_ids[0] if paper_ids and len(paper_ids) == 1 else None

        graph_request = GraphSearchRequest(
            query=query,
            paper_id=paper_id,
            max_hops=self._max_hops,
            max_nodes=self._max_nodes,
            include_evidence=True,
        )
        graph_response = self._graph.search(graph_request)

        supporting_chunk_ids: list[str] = list(graph_response.supporting_chunk_ids)

        if supporting_chunk_ids:
            chunks = self._dense.search(
                query=query,
                top_k=top_k,
                paper_ids=list(paper_ids) if paper_ids else None,
            )
            chunk_id_set = set(supporting_chunk_ids)
            graph_boosted: list[RetrievalChunk] = []
            other: list[RetrievalChunk] = []
            for chunk in chunks:
                if chunk.chunk_id in chunk_id_set:
                    graph_boosted.append(
                        RetrievalChunk(
                            chunk_id=chunk.chunk_id,
                            paper_id=chunk.paper_id,
                            paper_title=chunk.paper_title,
                            section_name=chunk.section_name,
                            page_number=chunk.page_number,
                            text=chunk.text,
                            score=chunk.score * 1.2,
                        )
                    )
                else:
                    other.append(chunk)
            merged = sorted(graph_boosted + other, key=lambda c: c.score, reverse=True)
            return merged[:top_k]

        # fallback: build a label-enriched query from matched node labels
        node_labels = [node.label for node in graph_response.matched_nodes]
        if node_labels:
            enriched_query = f"{query} {' '.join(node_labels[:5])}"
        else:
            enriched_query = query

        return self._dense.search(
            query=enriched_query,
            top_k=top_k,
            paper_ids=list(paper_ids) if paper_ids else None,
        )
