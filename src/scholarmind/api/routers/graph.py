"""Graph router for knowledge graph build, query, and search."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from scholarmind.graph.schemas import (
    GraphBuildResponse,
    GraphSearchRequest,
    GraphSearchResponse,
    GraphSubgraphRequest,
    PaperGraph,
)

router = APIRouter(prefix="/graph", tags=["graph"])


def _get_graph_service():
    """Placeholder, overridden by dependency injection."""
    raise NotImplementedError  # pragma: no cover


def _get_graph_query_service():
    """Placeholder, overridden by dependency injection."""
    raise NotImplementedError  # pragma: no cover


@router.post("/build/{paper_id}", response_model=GraphBuildResponse)
def build_graph(
    paper_id: str,
    service=Depends(_get_graph_service),
) -> GraphBuildResponse:
    """Build and persist a knowledge graph from a parsed paper.

    Requires the paper to be parsed first via POST /parsing/parse/{paper_id}.
    Returns node count, edge count, and supporting chunk ids.
    """
    try:
        return service.build_graph(paper_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/{paper_id}", response_model=PaperGraph)
def get_graph(
    paper_id: str,
    service=Depends(_get_graph_service),
) -> PaperGraph:
    """Return the full knowledge graph for a paper.

    Returns 404 if graph has not been built yet.
    """
    graph = service.get_graph(paper_id)
    if graph is None:
        raise HTTPException(
            status_code=404,
            detail=f"Graph not found for paper: {paper_id}",
        )
    return graph


@router.post("/search", response_model=GraphSearchResponse)
def search_graph(
    body: GraphSearchRequest,
    query_service=Depends(_get_graph_query_service),
) -> GraphSearchResponse:
    """Search the knowledge graph by query string.

    Performs normalized entity match and optional neighbor expansion.
    Filter by paper_id, node_types, relation_types, and max_hops.
    Returns matched nodes, edges, subgraph, and supporting chunk ids.
    """
    try:
        return query_service.search(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/subgraph", response_model=GraphSearchResponse)
def get_subgraph(
    body: GraphSubgraphRequest,
    query_service=Depends(_get_graph_query_service),
) -> GraphSearchResponse:
    """Extract a subgraph starting from specific seed node ids.

    Performs neighbor expansion from seeds up to max_hops.
    Filter by relation_types.
    Returns the expanded subgraph and supporting chunk ids.
    """
    try:
        return query_service.get_subgraph(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
