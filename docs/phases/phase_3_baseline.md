Phase 3 - Baseline Research Assistant Core

User
 |
 +--> POST /retrieval/search
 |       |
 |       v
 |   RetrievalService
 |       |
 |       v
 |   DenseRetriever
 |       |
 |       v
 |   Qdrant dense search
 |       |
 |       v
 |   top-k ranked chunks
 |
 +--> POST /analysis/qa
 |       |
 |       v
 |   AnalysisService
 |       |
 |       +--> RetrievalService
 |       |       |
 |       |       v
 |       |   DenseRetriever
 |       |       |
 |       |       v
 |       |   ranked chunks
 |       |
 |       +--> weak-context threshold check
 |       |
 |       +--> ContextBuilder
 |       |       |
 |       |       v
 |       |   prompt context with citation markers
 |       |
 |       +--> LLM Provider
 |               |
 |               +--> HuggingFace Inference API
 |               \--> FakeLLMProvider fallback
 |       
 |       v
 |   grounded answer + citations
 |
 +--> POST /analysis/summarize
 |       |
 |       v
 |   AnalysisService
 |       |
 |       +--> RetrievalService
 |       +--> ContextBuilder
 |       +--> LLM Provider
 |       v
 |   grounded summary + citations
 |
 \--> POST /analysis/summarize-section
         |
         v
     AnalysisService
         |
         +--> RetrievalService
         +--> section filter
         +--> ContextBuilder
         +--> LLM Provider
         v
     grounded section summary + citations


Grounding Rules
- Answers must cite retrieved context
- Citation format: [PaperTitle, section, p.N]
- If context is weak: return honesty response
- No hybrid retrieval in this phase
- No reranker in this phase
File:
docs\phases\phase_3_baseline.md

Markdown

# Phase 3 — Baseline Research Assistant Core

## Goal

Phase 3 implements the baseline dense-RAG assistant for ScholarMind.

This phase establishes the vanilla retrieval-and-generation baseline that later
phases will compare against.

Main capabilities added:

- Dense retrieval over indexed paper chunks
- Grounded single-paper and multi-paper QA
- Grounded paper summarization
- Grounded section-level summarization
- Weak-context honesty handling
- Provider-agnostic LLM abstraction with zero-cost default behavior

This phase is the baseline system for the research question:

> Does structure-aware and graph-enhanced hybrid retrieval improve answer
> quality and citation grounding over vanilla dense RAG for AI/ML paper
> analysis?

---

## Implemented Components

### Retrieval module

Files:

- `src/scholarmind/retrieval/schemas.py`
- `src/scholarmind/retrieval/errors.py`
- `src/scholarmind/retrieval/dense.py`
- `src/scholarmind/retrieval/service.py`

Responsibilities:

- Embed user queries
- Search local Qdrant collection
- Return ranked chunks with metadata
- Support optional `paper_ids` filtering
- Normalize hit payloads into stable retrieval schemas

### Analysis module

Files:

- `src/scholarmind/analysis/schemas.py`
- `src/scholarmind/analysis/errors.py`
- `src/scholarmind/analysis/prompts.py`
- `src/scholarmind/analysis/context_builder.py`
- `src/scholarmind/analysis/llm_provider.py`
- `src/scholarmind/analysis/qa.py`
- `src/scholarmind/analysis/summarizer.py`
- `src/scholarmind/analysis/service.py`

Responsibilities:

- Build prompt context from ranked chunks
- Enforce citation-grounded prompting
- Support QA and summarization flows
- Return honesty response for weak context
- Expose provider abstraction for real and fake LLM backends

### API layer

New routers:

- `src/scholarmind/api/routers/retrieval.py`
- `src/scholarmind/api/routers/analysis.py`

Updated:

- `src/scholarmind/api/dependencies.py`
- `src/scholarmind/api/app.py`
- `src/scholarmind/__init__.py`

---

## API Endpoints Added

### Dense retrieval

`POST /retrieval/search`

Request:

```json
{
  "query": "transformer architecture",
  "top_k": 5,
  "paper_ids": ["paper-1"]
}
Response:

JSON

{
  "query": "transformer architecture",
  "top_k": 5,
  "paper_ids": ["paper-1"],
  "total_hits": 3,
  "chunks": [
    {
      "chunk_id": "chunk-123",
      "paper_id": "paper-1",
      "paper_title": "Example Paper",
      "section_name": "method",
      "page_number": 4,
      "text": " ... ",
      "score": 0.84
    }
  ]
}
Grounded QA
POST /analysis/qa

Request:

JSON

{
  "question": "What architecture is used?",
  "top_k": 5,
  "paper_ids": ["paper-1"]
}
Response:

JSON

{
  "question": "What architecture is used?",
  "answer": "The paper uses ... [Example Paper, method, p.4]",
  "citations": [
    {
      "chunk_id": "chunk-123",
      "paper_id": "paper-1",
      "paper_title": "Example Paper",
      "section_name": "method",
      "page_number": 4
    }
  ],
  "weak_context": false
}
Full summarization
POST /analysis/summarize

Section summarization
POST /analysis/summarize-section

LLM Provider Strategy
Default behavior
If HF_TOKEN is present:
use HuggingFaceLLMProvider
If HF_TOKEN is absent:
fall back to FakeLLMProvider
Supported architecture
All providers sit behind:

BaseLLMProvider
Current built-in providers:

FakeLLMProvider
HuggingFaceLLMProvider
Planned optional BYO providers:

OpenAILLMProvider
AnthropicLLMProvider
Current defaults
Model:
meta-llama/Llama-3.2-3B-Instruct
Env override:
LLM_MODEL
Timeout:
60
Max output tokens:
800
Temperature:
0.2
Citation Grounding Rules
This phase enforces citation-grounded prompting.

Required citation format:

text

[PaperTitle, section, p.N]
Rules:

Answer only from retrieved context
Do not invent claims or citations
If context is weak, answer honestly
Preserve paper title, section name, and page number in citations
Weak-Context Honesty
Threshold source:

env variable:
WEAK_CONTEXT_THRESHOLD
Default:

0.3
Behavior:

If top-1 similarity score is below threshold, QA returns:

text

The available context is not sufficient to answer this question with confidence.
For summarization, weak context produces a similar honesty response instead of
forcing a fabricated summary.

Baseline Scope
Included in Phase 3:

Dense retrieval only
No hybrid retrieval
No sparse retrieval in answer generation
No reranker
No graph signals
No Persian mode
No code generation
No workflow orchestration UI
This is intentional because Phase 3 is the controlled baseline for later
research comparison.

Testing Strategy
Added tests:

Unit
tests/unit/test_retrieval_dense.py
tests/unit/test_context_builder.py
tests/unit/test_llm_fake.py
tests/unit/test_qa.py
tests/unit/test_summarizer.py
Integration
tests/integration/test_qa_flow.py
tests/integration/test_summarize_flow.py
Test principles:

Fake embedder only
Fake LLM only
No external LLM calls in CI
Isolated temp data directories per test
Deterministic outputs for grounding checks
Known Limitations in Phase 3
Retrieval is dense-only
No reranking step
Prompt grounding is strong but not parser-enforced post-generation
Fake LLM is deterministic and does not reflect real generation quality
HuggingFace inference quality depends on model availability and rate limits
Retrieval quality has not yet been benchmarked formally
These are addressed in later phases.

Output of This Phase
Phase 3 delivers the first end-to-end assistant behavior:

paper indexed in Qdrant
dense retrieval returns ranked chunks
chunks are packed into grounded prompt context
LLM generates answer or summary
response returns with structured citations
weak-context path avoids hallucinated confidence
This forms the baseline system for Phase 4 evaluation and later hybrid/graph
comparisons.