# ScholarMind Architecture (Skeleton)

This document will grow across phases. For Phase 0, only the skeleton
package layout is committed.

## Package layout

- `src/scholarmind/api` — FastAPI application and routers
- `src/scholarmind/discovery` — Multi-source paper discovery
- `src/scholarmind/ingestion` — PDF download and upload handling
- `src/scholarmind/parsing` — PDF parsing and canonical JSON
- `src/scholarmind/indexing` — Chunking and vector index integration
- `src/scholarmind/retrieval` — Dense, sparse, hybrid retrieval
- `src/scholarmind/analysis` — LLM-powered analysis and summarization
- `src/scholarmind/persian` — Persian translation and explanation
- `src/scholarmind/codegen` — Educational method-to-code generation
- `src/scholarmind/graph` — Knowledge graph construction and queries
- `src/scholarmind/evaluation` — RAG and pipeline evaluation harness
- `src/scholarmind/orchestration` — LangGraph workflows and SSE
- `src/scholarmind/ui` — UI wiring
- `src/scholarmind/utils` — Shared utilities


# pipline diagram
                                      +----------------------+
                                      |   User Topic Query   |
                                      | keywords / question  |
                                      +----------+-----------+
                                                 |
                                                 v
                              +------------------------------------------+
                              | Multi-Source Discovery Layer             |
                              | arXiv / OpenAlex / Semantic Scholar      |
                              | Crossref / Unpaywall (OA resolution)     |
                              +-------------------+----------------------+
                                                  |
                                                  v
                                      +----------------------+
                                      | Normalize + Dedup    |
                                      | rank + OA detection  |
                                      +----------+-----------+
                                                 |
                                                 v
+----------------------+               +----------------------+               +----------------------+
|   User PDF Upload    |-------------->| Workspace Library    |<--------------| PDF Downloader       |
| one or more papers   |               | metadata + files     |               | legal OA only        |
+----------+-----------+               +----------+-----------+               +----------+-----------+
           |                                      |                                      |
           +--------------------------------------+--------------------------------------+
                                                  |
                                                  v
                                      +----------------------+
                                      | PDF Parsing Layer    |
                                      | text / sections      |
                                      | tables / captions    |
                                      | references           |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | Canonical Parsed     |
                                      | JSON per paper       |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | Section-Aware        |
                                      | Chunking             |
                                      +----------+-----------+
                                                 |
                    +----------------------------+----------------------------+
                    |                                                         |
                    v                                                         v
      +------------------------------+                         +------------------------------+
      | Dense Embedding Index        |                         | Sparse / BM25 Index          |
      | Qdrant                       |                         | keyword retrieval            |
      +--------------+---------------+                         +---------------+--------------+
                     |                                                         |
                     +----------------------------+----------------------------+
                                                  |
                                                  v
                                      +----------------------+
                                      | Hybrid Retrieval     |
                                      | dense + sparse       |
                                      | metadata filters     |
                                      | graph signals        |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | Cross-Encoder        |
                                      | Reranker             |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | Context Builder      |
                                      | citation packing     |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | LLM Analysis Layer   |
                                      | QA / summary         |
                                      | compare / extract    |
                                      +----+-----+-----+-----+
                                           |     |     |
             +-----------------------------+     |     +------------------------------+
             |                                   |                                    |
             v                                   v                                    v
+------------------------------+   +------------------------------+      +------------------------------+
| Persian Translate            |   | Persian Explain              |      | Method-to-Code Generator     |
| accurate translation         |   | concise/standard/detailed    |      | educational snippet only     |
+------------------------------+   +------------------------------+      +------------------------------+

                                                  |
                                                  v
                                      +----------------------+
                                      | Structured Entities  |
                                      | task/method/data...  |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | Knowledge Graph      |
                                      | paper/method/data    |
                                      | cites/uses/reports   |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | Graph Analysis       |
                                      | graph-aware signals  |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | Evaluation Harness   |
                                      | RAGAS + custom eval  |
                                      | retrieval comparison |
                                      +----------+-----------+
                                                 |
                                                 v
                                      +----------------------+
                                      | API + UI Layer       |
                                      | LangGraph workflow   |
                                      | SSE progress         |
                                      +----------------------+


# mind map 

ScholarMind
|
+-- Product Surface
|   |
|   +-- Search
|   +-- Upload
|   +-- Library
|   +-- Analyze
|   +-- Compare
|   +-- Graph
|   +-- Settings
|
+-- Discovery & Acquisition
|   |
|   +-- arXiv connector
|   +-- OpenAlex connector
|   +-- Semantic Scholar connector
|   +-- Crossref / Unpaywall
|   +-- OA PDF downloader
|   +-- dedup + merge ranking
|
+-- Document Understanding
|   |
|   +-- PDF validation
|   +-- section extraction
|   +-- page mapping
|   +-- table text extraction
|   +-- figure caption extraction
|   +-- references parsing
|   +-- canonical parsed JSON
|
+-- Retrieval
|   |
|   +-- section-aware chunking
|   +-- embeddings
|   +-- Qdrant dense index
|   +-- BM25 sparse index
|   +-- metadata filters
|   +-- hybrid merge
|   +-- reranker
|
+-- Analysis
|   |
|   +-- single-paper QA
|   +-- multi-paper QA
|   +-- citation grounding
|   +-- one-paper summary
|   +-- survey-style summary
|   +-- key findings
|
+-- Persian Support
|   |
|   +-- translate to Persian
|   +-- explain in Persian
|   |   +-- concise
|   |   +-- standard
|   |   +-- detailed
|   +-- RTL rendering
|
+-- Structured Intelligence
|   |
|   +-- task extraction
|   +-- method extraction
|   +-- dataset extraction
|   +-- metric extraction
|   +-- score extraction
|   +-- baseline extraction
|   +-- comparison tables
|   +-- evidence tables
|   +-- export JSON / CSV
|
+-- Educational Code Generation
|   |
|   +-- method understanding
|   +-- conceptual code mapping
|   +-- disclaimer injection
|
+-- Knowledge Graph
|   |
|   +-- nodes: paper/method/dataset/metric
|   +-- edges: cites/uses/evaluated_on/reports/outperforms
|   +-- visualization
|   +-- graph queries
|   +-- graph-aware retrieval signals
|
+-- Evaluation
|   |
|   +-- gold QA set
|   +-- retrieval benchmarks
|   +-- RAGAS
|   +-- citation accuracy
|   +-- entity extraction correctness
|   +-- Persian usefulness rubric
|
+-- Orchestration & Serving
|   |
|   +-- LangGraph workflows
|   +-- FastAPI
|   +-- SSE progress
|   +-- settings provider layer
|   +-- logging
|   +-- caching
|
+-- MLOps / Engineering
    |
    +-- tests
    +-- CI
    +-- Dockerfile
    +-- Dockerfile.prod
    +-- config / secrets
    +-- docs
    +-- release tagging

# control-flow diagram for API / serving layer

+--------------------------------------------------------------+
|                           UI Layer                           |
| Search | Upload | Library | Analyze | Compare | Graph | Settings |
+-------------------------------+------------------------------+
                                |
                                v
+--------------------------------------------------------------+
|                        FastAPI Gateway                       |
| routers / validation / response models / error handling      |
+-------------------------------+------------------------------+
                                |
                                v
+--------------------------------------------------------------+
|                    LangGraph Workflow Layer                  |
| search->download->parse->index->analyze                      |
| upload->parse->index->analyze                                |
| compare / graph / export workflows                           |
+-------------------+-------------------+----------------------+
                    |                   | 
                    |                   +----------------------+
                    |                                          |
                    v                                          v
       +--------------------------+               +--------------------------+
       | Progress Event Bus       |               | Service Layer            |
       | SSE status streaming     |               | discovery / parsing /    |
       | step updates / failures  |               | retrieval / LLM / graph  |
       +------------+-------------+               +------------+-------------+
                    |                                          |
                    v                                          v
       +--------------------------+               +--------------------------+
       | Client Progress Panel    |               | Data / Artifact Layer    |
       | current step / logs      |               | SQLite / files / Qdrant  |
       +--------------------------+               | sparse index / JSON       |
                                                  +------------+-------------+
                                                               |
                                                               v
                                                  +--------------------------+
                                                  | External Systems         |
                                                  | APIs / OA PDFs / models  |
                                                  +--------------------------+
