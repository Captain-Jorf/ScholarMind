"""Workflow orchestration schemas."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class WorkflowType(str, Enum):
    """Supported workflow types."""

    PAPER_PROCESS = "paper_process"
    ANALYSIS = "analysis"


class JobStatus(str, Enum):
    """Possible states for a workflow job."""

    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowStep(str, Enum):
    """Individual steps within workflows."""

    # paper-process steps
    PARSE = "parse"
    INDEX = "index"
    BUILD_GRAPH = "build_graph"
    FINALIZE = "finalize"

    # analysis steps
    PREPARE_RETRIEVAL = "prepare_retrieval"
    RETRIEVE_CONTEXT = "retrieve_context"
    RUN_ANALYSIS = "run_analysis"
    FINALIZE_ANALYSIS = "finalize_analysis"


class StepStatus(str, Enum):
    """Status of an individual step."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


# ── Request Models ───────────────────────────────────────────


class PaperProcessRequest(BaseModel):
    """Request to start a paper-process workflow."""

    paper_id: str


class AnalysisWorkflowRequest(BaseModel):
    """Request to start an analysis workflow."""

    paper_id: str
    analysis_type: str = Field(
        ...,
        description="One of: qa, summarize, summarize-section, explain-persian, summarize-persian, generate-code",
    )
    query: str = ""
    retrieval_mode: str = Field(
        default="HYBRID",
        description="DENSE | HYBRID | GRAPH | HYBRID_GRAPH",
    )
    top_k: int = Field(default=5, ge=1, le=20)
    section_title: str | None = None
    style: str | None = None

    @field_validator("retrieval_mode")
    @classmethod
    def _normalize_retrieval_mode(cls, value: str) -> str:
        normalized = (value or "HYBRID").strip().upper()
        allowed = {"DENSE", "HYBRID", "GRAPH", "HYBRID_GRAPH"}
        if normalized not in allowed:
            raise ValueError(
                f"invalid retrieval_mode: {value!r} (allowed: {sorted(allowed)})"
            )
        return normalized

    @field_validator("analysis_type")
    @classmethod
    def _normalize_analysis_type(cls, value: str) -> str:
        normalized = (value or "").strip().lower()
        allowed = {
            "qa",
            "summarize",
            "summarize-section",
            "explain-persian",
            "summarize-persian",
            "generate-code",
        }
        if normalized not in allowed:
            raise ValueError(
                f"invalid analysis_type: {value!r} (allowed: {sorted(allowed)})"
            )
        return normalized


# ── Step Event ───────────────────────────────────────────────


class StepEvent(BaseModel):
    """A single step-level event for progress tracking."""

    step: WorkflowStep
    status: StepStatus
    message: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ── Artifact References ─────────────────────────────────────


class ArtifactRefs(BaseModel):
    """References to artifacts produced by a workflow."""

    parsed_paper_path: str | None = None
    graph_path: str | None = None
    index_stats: dict | None = None
    response_id: str | None = None
    source_chunk_ids: list[str] | None = None
    graph_context_used: bool | None = None


# ── Result Payloads ──────────────────────────────────────────


class PaperProcessResult(BaseModel):
    """Result payload for paper-process workflow."""

    paper_id: str
    parse_status: StepStatus = StepStatus.PENDING
    index_status: StepStatus = StepStatus.PENDING
    graph_status: StepStatus = StepStatus.PENDING
    node_count: int = 0
    edge_count: int = 0
    artifact_refs: ArtifactRefs = Field(default_factory=ArtifactRefs)
    final_message: str = ""


class AnalysisResult(BaseModel):
    """Result payload for analysis workflow."""

    paper_id: str
    analysis_type: str = ""
    retrieval_mode: str = ""
    top_k: int = 5
    result_preview: str = ""
    citation_count: int = 0
    artifact_refs: ArtifactRefs = Field(default_factory=ArtifactRefs)
    final_message: str = ""


# ── Job Response ─────────────────────────────────────────────


class JobResponse(BaseModel):
    """Full job state returned to clients."""

    job_id: str
    workflow_type: WorkflowType
    paper_id: str
    status: JobStatus
    current_step: WorkflowStep | None = None
    progress_percent: int = Field(default=0, ge=0, le=100)
    steps: list[StepEvent] = Field(default_factory=list)
    result: PaperProcessResult | AnalysisResult | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    updated_at: datetime | None = None
    completed_at: datetime | None = None


class JobListResponse(BaseModel):
    """Response for listing jobs."""

    jobs: list[JobResponse]
    total: int
