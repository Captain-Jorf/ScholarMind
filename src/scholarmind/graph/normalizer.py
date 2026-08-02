from __future__ import annotations

import re

from scholarmind.graph.schemas import GraphNodeType, GraphRelationType

_WHITESPACE_RE = re.compile(r"\s+")
_NON_SLUG_RE = re.compile(r"[^a-z0-9]+")


def collapse_whitespace(value: str) -> str:
    return _WHITESPACE_RE.sub(" ", value.strip())


def clean_entity_label(value: str) -> str:
    cleaned = collapse_whitespace(value)
    cleaned = cleaned.strip(" \t\r\n.,;:()[]{}\"'`")
    return collapse_whitespace(cleaned)


def normalize_graph_label(value: str) -> str:
    cleaned = clean_entity_label(value)
    return cleaned.casefold()


def slugify_graph_label(value: str) -> str:
    normalized = normalize_graph_label(value)
    slug = _NON_SLUG_RE.sub("-", normalized).strip("-")
    return slug or "item"


def make_graph_node_id(
    paper_id: str,
    node_type: GraphNodeType | str,
    label: str,
) -> str:
    node_type_value = node_type.value if isinstance(node_type, GraphNodeType) else str(node_type)
    return f"{paper_id}:node:{node_type_value}:{slugify_graph_label(label)}"


def make_graph_edge_id(
    paper_id: str,
    relation_type: GraphRelationType | str,
    source_node_id: str,
    target_node_id: str,
) -> str:
    relation_type_value = (
        relation_type.value if isinstance(relation_type, GraphRelationType) else str(relation_type)
    )
    src_slug = slugify_graph_label(source_node_id)
    tgt_slug = slugify_graph_label(target_node_id)
    return f"{paper_id}:edge:{relation_type_value}:{src_slug}:{tgt_slug}"

