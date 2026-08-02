# Phase 6 — Knowledge Graph and Graph-Augmented Retrieval

## Version
`0.7.0` — tag `v0.7.0-phase6-knowledge-graph`

## Research Question Addressed
> Does structure-aware + graph-enhanced hybrid retrieval improve answer quality
> and citation grounding compared to vanilla dense RAG for AI/ML paper analysis?

Phase 6 adds the **graph augmentation** layer that completes the primary
retrieval story for this research question.

---

## What Was Built

### Graph Construction
- `HeuristicGraphExtractor` — rule-based, deterministic, zero-cost
- Entity types: `method`, `dataset`, `metric`, `task`, `model`, `component`
- Relation types: `uses`, `evaluated_on`, `measured_by`, `improves`,
  `compared_to`, `part_of`, `applied_to`
- Evidence attached to every node and edge:
  - `section_name`, `page_number`, `evidence_text`

### Graph Storage
- Pure JSON adjacency — no new dependencies
- One file per paper: `data/graphs/{paper_id}.json`
- CRUD: `save`, `load`, `exists`, `delete`, `list_paper_ids`

### Graph Query
- Normalized label match (casefold + whitespace collapse)
- BFS neighbor expansion with configurable `max_hops` (0–3)
- Relation type filtering
- Evidence stripping (optional for lightweight responses)

### Graph-Augmented Retrieval
- `mode=graph` — entity match → dense retrieval with graph-boost (×1.2)
- `mode=hybrid_graph` — RRF fusion of graph + hybrid candidates
- Baseline modes `dense` and `hybrid` unchanged

### API Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | `/graph/build/{paper_id}` | Build and persist graph |
| GET  | `/graph/{paper_id}` | Retrieve full graph |
| POST | `/graph/search` | Entity search + neighbor expansion |
| POST | `/graph/subgraph` | Subgraph from seed nodes |
| POST | `/retrieval/search` | Extended with `graph` and `hybrid_graph` modes |

---

## Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Extraction | heuristic/rule-based | zero-cost, deterministic, testable |
| Storage | pure JSON | no dependency, portable, debuggable |
| Retrieval integration | additive | baseline not broken |
| Build trigger | separate endpoint | decoupled, rebuildable |
| Graph modes | GRAPH + HYBRID_GRAPH | enables ablation study |

---

## Test Coverage

| Suite | Tests | Status |
|-------|-------|--------|
| `test_graph_schemas` | 3 | ✅ |
| `test_graph_extractor` | 10 | ✅ |
| `test_graph_storage` | 2 | ✅ |
| `test_graph_service` | 3 | ✅ |
| `test_graph_query` | 9 | ✅ |
| `test_graph_retriever` | 5 | ✅ |
| `test_graph_flow` (integration) | 7 | ✅ |
| `test_graph_retrieval_flow` (integration) | 4 | ✅ |
| **Total Phase 6** | **43** | ✅ |
| **Total Project** | **273** | ✅ |

Coverage: **85%**

---

## Constraints Maintained
- ✅ Zero-cost — no paid API, no new paid dependency
- ✅ Windows + PowerShell only
- ✅ Frozen signatures not broken
- ✅ FakeEmbedder / FakeLLM in tests
- ✅ Citation grounding preserved
- ✅ Baseline retrieval (dense, hybrid) unchanged
