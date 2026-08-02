from __future__ import annotations

from collections import deque

from scholarmind.graph.normalizer import normalize_graph_label
from scholarmind.graph.schemas import (
    GraphEdge,
    GraphNode,
    GraphNodeType,
    GraphRelationType,
    GraphSearchRequest,
    GraphSearchResponse,
    GraphSubgraphRequest,
    PaperGraph,
)
from scholarmind.graph.storage import GraphStorage


class GraphQueryService:
    def __init__(self, storage: GraphStorage) -> None:
        self._storage = storage

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search(self, request: GraphSearchRequest) -> GraphSearchResponse:
        graphs = self._load_graphs(paper_id=request.paper_id)
        if not graphs:
            return GraphSearchResponse(
                query=request.query,
                paper_id=request.paper_id,
            )

        query_normalized = normalize_graph_label(request.query)

        matched_nodes: list[GraphNode] = []
        for graph in graphs:
            matched_nodes.extend(
                self._match_nodes(
                    graph=graph,
                    query_normalized=query_normalized,
                    node_types=request.node_types,
                    max_nodes=request.max_nodes,
                )
            )

        matched_nodes = self._dedupe_nodes(matched_nodes)[: request.max_nodes]

        expanded_nodes, expanded_edges = self._expand_from_seeds(
            graphs=graphs,
            seed_node_ids={node.node_id for node in matched_nodes},
            relation_types=request.relation_types,
            max_hops=request.max_hops,
            max_nodes=request.max_nodes,
        )

        all_nodes = self._dedupe_nodes(matched_nodes + expanded_nodes)[: request.max_nodes]
        all_edges = self._dedupe_edges(expanded_edges)

        if not request.include_evidence:
            all_nodes = self._strip_evidence_nodes(all_nodes)
            all_edges = self._strip_evidence_edges(all_edges)
            matched_nodes = self._strip_evidence_nodes(matched_nodes)

        subgraph = self._build_subgraph(
            paper_id=request.paper_id,
            nodes=all_nodes,
            edges=all_edges,
        )

        return GraphSearchResponse(
            query=request.query,
            paper_id=request.paper_id,
            matched_nodes=matched_nodes,
            edges=all_edges,
            subgraph=subgraph,
        )

    def get_subgraph(self, request: GraphSubgraphRequest) -> GraphSearchResponse:
        graph = self._storage.load(request.paper_id)
        if graph is None:
            return GraphSearchResponse(
                query=f"subgraph:{request.paper_id}",
                paper_id=request.paper_id,
            )

        expanded_nodes, expanded_edges = self._expand_from_seeds(
            graphs=[graph],
            seed_node_ids=set(request.seed_node_ids),
            relation_types=request.relation_types,
            max_hops=request.max_hops,
            max_nodes=request.max_nodes,
        )

        seed_nodes = [
            node for node in graph.nodes
            if node.node_id in set(request.seed_node_ids)
        ]
        all_nodes = self._dedupe_nodes(seed_nodes + expanded_nodes)[: request.max_nodes]
        all_edges = self._dedupe_edges(expanded_edges)

        if not request.include_evidence:
            all_nodes = self._strip_evidence_nodes(all_nodes)
            all_edges = self._strip_evidence_edges(all_edges)

        subgraph = self._build_subgraph(
            paper_id=request.paper_id,
            nodes=all_nodes,
            edges=all_edges,
        )

        return GraphSearchResponse(
            query=f"subgraph:{request.paper_id}",
            paper_id=request.paper_id,
            matched_nodes=seed_nodes,
            edges=all_edges,
            subgraph=subgraph,
        )

    def get_paper_graph(self, paper_id: str) -> PaperGraph | None:
        return self._storage.load(paper_id)

    def get_nodes_by_type(
        self,
        paper_id: str,
        node_type: GraphNodeType,
    ) -> list[GraphNode]:
        graph = self._storage.load(paper_id)
        if graph is None:
            return []
        return [node for node in graph.nodes if node.node_type == node_type]

    def get_edges_by_relation(
        self,
        paper_id: str,
        relation_type: GraphRelationType,
    ) -> list[GraphEdge]:
        graph = self._storage.load(paper_id)
        if graph is None:
            return []
        return [edge for edge in graph.edges if edge.relation_type == relation_type]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_graphs(self, paper_id: str | None) -> list[PaperGraph]:
        if paper_id is not None:
            graph = self._storage.load(paper_id)
            return [graph] if graph is not None else []
        paper_ids = self._storage.list_paper_ids()
        graphs: list[PaperGraph] = []
        for pid in paper_ids:
            graph = self._storage.load(pid)
            if graph is not None:
                graphs.append(graph)
        return graphs

    def _match_nodes(
        self,
        graph: PaperGraph,
        query_normalized: str,
        node_types: list[GraphNodeType],
        max_nodes: int,
    ) -> list[GraphNode]:
        results: list[GraphNode] = []
        for node in graph.nodes:
            if node_types and node.node_type not in node_types:
                continue
            node_norm = node.normalized_label or ""
            if query_normalized in node_norm or node_norm in query_normalized:
                results.append(node)
            if len(results) >= max_nodes:
                break
        return results

    def _expand_from_seeds(
        self,
        graphs: list[PaperGraph],
        seed_node_ids: set[str],
        relation_types: list[GraphRelationType],
        max_hops: int,
        max_nodes: int,
    ) -> tuple[list[GraphNode], list[GraphEdge]]:
        if max_hops == 0 or not seed_node_ids:
            return [], []

        node_index: dict[str, GraphNode] = {}
        adjacency: dict[str, list[str]] = {}
        edge_index: dict[tuple[str, str], list[GraphEdge]] = {}

        for graph in graphs:
            for node in graph.nodes:
                node_index[node.node_id] = node
            for node_id, neighbors in graph.adjacency.items():
                adjacency.setdefault(node_id, []).extend(neighbors)
            for edge in graph.edges:
                key = (edge.source_node_id, edge.target_node_id)
                edge_index.setdefault(key, []).append(edge)
                rev_key = (edge.target_node_id, edge.source_node_id)
                edge_index.setdefault(rev_key, []).append(edge)

        visited: set[str] = set(seed_node_ids)
        frontier: deque[tuple[str, int]] = deque(
            (node_id, 0) for node_id in seed_node_ids
        )
        expanded_node_ids: list[str] = []
        collected_edges: list[GraphEdge] = []

        while frontier:
            current_id, hop = frontier.popleft()
            if hop >= max_hops:
                continue
            for neighbor_id in adjacency.get(current_id, []):
                edges = edge_index.get((current_id, neighbor_id), [])
                if relation_types:
                    edges = [e for e in edges if e.relation_type in relation_types]
                if not edges and relation_types:
                    continue
                collected_edges.extend(edges)
                if neighbor_id not in visited:
                    visited.add(neighbor_id)
                    expanded_node_ids.append(neighbor_id)
                    if len(visited) < max_nodes:
                        frontier.append((neighbor_id, hop + 1))

        expanded_nodes = [
            node_index[node_id]
            for node_id in expanded_node_ids
            if node_id in node_index
        ]
        return expanded_nodes, self._dedupe_edges(collected_edges)

    def _build_subgraph(
        self,
        paper_id: str | None,
        nodes: list[GraphNode],
        edges: list[GraphEdge],
    ) -> PaperGraph | None:
        if not nodes:
            return None
        node_ids = {node.node_id for node in nodes}
        valid_edges = [
            edge for edge in edges
            if edge.source_node_id in node_ids and edge.target_node_id in node_ids
        ]
        first_paper_id = paper_id or (nodes[0].paper_id if nodes else "unknown")
        return PaperGraph(
            paper_id=first_paper_id,
            nodes=nodes,
            edges=valid_edges,
        )

    def _dedupe_nodes(self, nodes: list[GraphNode]) -> list[GraphNode]:
        seen: set[str] = set()
        result: list[GraphNode] = []
        for node in nodes:
            if node.node_id not in seen:
                seen.add(node.node_id)
                result.append(node)
        return result

    def _dedupe_edges(self, edges: list[GraphEdge]) -> list[GraphEdge]:
        seen: set[str] = set()
        result: list[GraphEdge] = []
        for edge in edges:
            if edge.edge_id not in seen:
                seen.add(edge.edge_id)
                result.append(edge)
        return result

    def _strip_evidence_nodes(self, nodes: list[GraphNode]) -> list[GraphNode]:
        result: list[GraphNode] = []
        for node in nodes:
            result.append(
                GraphNode(
                    node_id=node.node_id,
                    paper_id=node.paper_id,
                    label=node.label,
                    normalized_label=node.normalized_label,
                    node_type=node.node_type,
                    evidence=[],
                )
            )
        return result

    def _strip_evidence_edges(self, edges: list[GraphEdge]) -> list[GraphEdge]:
        result: list[GraphEdge] = []
        for edge in edges:
            result.append(
                GraphEdge(
                    edge_id=edge.edge_id,
                    paper_id=edge.paper_id,
                    source_node_id=edge.source_node_id,
                    target_node_id=edge.target_node_id,
                    relation_type=edge.relation_type,
                    evidence=[],
                    confidence=edge.confidence,
                )
            )
        return result

