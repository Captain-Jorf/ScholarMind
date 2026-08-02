from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _normalize_text(value: str) -> str:
    collapsed = re.sub(r"\s+", " ", value.strip())
    return collapsed.casefold()


def _unique_strings(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = value.strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        result.append(cleaned)
    return result


def _collect_chunk_ids_from_evidence(evidence_items: list[GraphEvidence]) -> list[str]:
    chunk_ids: list[str] = []
    for evidence in evidence_items:
        chunk_ids.extend(evidence.supporting_chunk_ids)
    return _unique_strings(chunk_ids)


class GraphNodeType(str, Enum):
    METHOD = "method"
    DATASET = "dataset"
    METRIC = "metric"
    TASK = "task"
    MODEL = "model"
    COMPONENT = "component"


class GraphRelationType(str, Enum):
    USES = "uses"
    EVALUATED_ON = "evaluated_on"
    MEASURED_BY = "measured_by"
    IMPROVES = "improves"
    COMPARED_TO = "compared_to"
    PART_OF = "part_of"
    APPLIED_TO = "applied_to"


class GraphEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_name: str | None = None
    page_number: int | None = Field(default=None, ge=1)
    supporting_chunk_ids: list[str] = Field(default_factory=list)
    evidence_text: str | None = None

    @field_validator("section_name", "evidence_text")
    @classmethod
    def _clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = re.sub(r"\s+", " ", value.strip())
        return cleaned or None

    @field_validator("supporting_chunk_ids")
    @classmethod
    def _dedupe_chunk_ids(cls, value: list[str]) -> list[str]:
        return _unique_strings(value)


class GraphNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: str
    paper_id: str
    label: str
    normalized_label: str | None = None
    node_type: GraphNodeType
    evidence: list[GraphEvidence] = Field(default_factory=list)

    @field_validator("node_id", "paper_id")
    @classmethod
    def _validate_required_ids(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("identifier must not be empty")
        return cleaned

    @field_validator("label")
    @classmethod
    def _validate_label(cls, value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value.strip())
        if not cleaned:
            raise ValueError("label must not be empty")
        return cleaned

    @model_validator(mode="after")
    def _ensure_normalized_label(self) -> GraphNode:
        base_value = self.normalized_label or self.label
        self.normalized_label = _normalize_text(base_value)
        return self

    @property
    def supporting_chunk_ids(self) -> list[str]:
        return _collect_chunk_ids_from_evidence(self.evidence)


class GraphEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edge_id: str
    paper_id: str
    source_node_id: str
    target_node_id: str
    relation_type: GraphRelationType
    evidence: list[GraphEvidence] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("edge_id", "paper_id", "source_node_id", "target_node_id")
    @classmethod
    def _validate_required_ids(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("identifier must not be empty")
        return cleaned

    @model_validator(mode="after")
    def _validate_distinct_nodes(self) -> GraphEdge:
        if self.source_node_id == self.target_node_id:
            raise ValueError("source_node_id and target_node_id must be different")
        return self

    @property
    def supporting_chunk_ids(self) -> list[str]:
        return _collect_chunk_ids_from_evidence(self.evidence)


class PaperGraph(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper_id: str
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    adjacency: dict[str, list[str]] = Field(default_factory=dict)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("paper_id")
    @classmethod
    def _validate_paper_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("paper_id must not be empty")
        return cleaned

    @model_validator(mode="after")
    def _validate_and_build(self) -> PaperGraph:
        node_ids = [node.node_id for node in self.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("duplicate node_id values are not allowed")

        edge_ids = [edge.edge_id for edge in self.edges]
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError("duplicate edge_id values are not allowed")

        valid_node_ids = set(node_ids)
        for edge in self.edges:
            if edge.source_node_id not in valid_node_ids:
                raise ValueError(f"edge references unknown source node: {edge.source_node_id}")
            if edge.target_node_id not in valid_node_ids:
                raise ValueError(f"edge references unknown target node: {edge.target_node_id}")

        rebuilt_adjacency: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
        for edge in self.edges:
            rebuilt_adjacency.setdefault(edge.source_node_id, []).append(edge.target_node_id)
            rebuilt_adjacency.setdefault(edge.target_node_id, []).append(edge.source_node_id)

        rebuilt_adjacency = {
            node_id: _unique_strings(neighbors)
            for node_id, neighbors in rebuilt_adjacency.items()
        }

        if self.adjacency:
            self.adjacency = {
                node_id: _unique_strings(neighbors)
                for node_id, neighbors in self.adjacency.items()
            }
            for node_id in node_ids:
                self.adjacency.setdefault(node_id, [])
        else:
            self.adjacency = rebuilt_adjacency

        return self

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    @property
    def supporting_chunk_ids(self) -> list[str]:
        chunk_ids: list[str] = []
        for node in self.nodes:
            chunk_ids.extend(node.supporting_chunk_ids)
        for edge in self.edges:
            chunk_ids.extend(edge.supporting_chunk_ids)
        return _unique_strings(chunk_ids)


class GraphBuildResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper_id: str
    node_count: int = Field(ge=0)
    edge_count: int = Field(ge=0)
    supporting_chunk_ids: list[str] = Field(default_factory=list)

    @field_validator("supporting_chunk_ids")
    @classmethod
    def _dedupe_chunk_ids(cls, value: list[str]) -> list[str]:
        return _unique_strings(value)


class GraphSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str
    paper_id: str | None = None
    node_types: list[GraphNodeType] = Field(default_factory=list)
    relation_types: list[GraphRelationType] = Field(default_factory=list)
    max_hops: int = Field(default=1, ge=0, le=3)
    max_nodes: int = Field(default=20, ge=1, le=200)
    include_evidence: bool = True

    @field_validator("query")
    @classmethod
    def _validate_query(cls, value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value.strip())
        if not cleaned:
            raise ValueError("query must not be empty")
        return cleaned

    @field_validator("paper_id")
    @classmethod
    def _clean_paper_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class GraphSubgraphRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper_id: str
    seed_node_ids: list[str]
    relation_types: list[GraphRelationType] = Field(default_factory=list)
    max_hops: int = Field(default=1, ge=0, le=3)
    max_nodes: int = Field(default=20, ge=1, le=200)
    include_evidence: bool = True

    @field_validator("paper_id")
    @classmethod
    def _validate_paper_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("paper_id must not be empty")
        return cleaned

    @field_validator("seed_node_ids")
    @classmethod
    def _validate_seed_node_ids(cls, value: list[str]) -> list[str]:
        cleaned = _unique_strings(value)
        if not cleaned:
            raise ValueError("seed_node_ids must not be empty")
        return cleaned


class GraphSearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str
    paper_id: str | None = None
    matched_nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    subgraph: PaperGraph | None = None
    supporting_chunk_ids: list[str] = Field(default_factory=list)
    explanation_text: str | None = None

    @field_validator("query")
    @classmethod
    def _validate_query(cls, value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value.strip())
        if not cleaned:
            raise ValueError("query must not be empty")
        return cleaned

    @field_validator("explanation_text")
    @classmethod
    def _clean_explanation_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = re.sub(r"\s+", " ", value.strip())
        return cleaned or None

    @model_validator(mode="after")
    def _populate_supporting_chunk_ids(self) -> GraphSearchResponse:
        if self.supporting_chunk_ids:
            self.supporting_chunk_ids = _unique_strings(self.supporting_chunk_ids)
            return self

        chunk_ids: list[str] = []
        for node in self.matched_nodes:
            chunk_ids.extend(node.supporting_chunk_ids)
        for edge in self.edges:
            chunk_ids.extend(edge.supporting_chunk_ids)
        if self.subgraph is not None:
            chunk_ids.extend(self.subgraph.supporting_chunk_ids)

        self.supporting_chunk_ids = _unique_strings(chunk_ids)
        return self
