"""UI routes rendering Jinja2 templates."""

# ruff: noqa: B008

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from scholarmind.graph.schemas import GraphNodeType, GraphRelationType
from scholarmind.orchestration.schemas import (
    AnalysisResult,
    JobStatus,
    PaperProcessResult,
    WorkflowType,
)
from scholarmind.ui.viewmodels import (
    TABS,
    AnalyzePageVM,
    ComparePageVM,
    DashboardVM,
    GraphPageVM,
    LibraryPageVM,
    SearchPageVM,
    SettingsPageVM,
    SimplePageVM,
    UploadPageVM,
    WorkflowDetailVM,
)

_TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))

router = APIRouter(prefix="/ui", tags=["ui"])


def _get_orchestration_service():
    """Placeholder, overridden by dependency injection."""
    raise NotImplementedError  # pragma: no cover


def _get_paper_repository():
    """Placeholder, overridden by dependency injection."""
    raise NotImplementedError  # pragma: no cover


# ── Dashboard ──────────────────────────────────────────────


@router.get("", response_class=HTMLResponse)
def dashboard(
    request: Request,
    service=Depends(_get_orchestration_service),
    papers=Depends(_get_paper_repository),
) -> HTMLResponse:
    """Render the dashboard page."""
    jobs_response = service.list_jobs(limit=20)
    recent_jobs = jobs_response.jobs

    running = sum(1 for j in recent_jobs if j.status == JobStatus.RUNNING)
    completed = sum(1 for j in recent_jobs if j.status == JobStatus.COMPLETED)
    failed = sum(1 for j in recent_jobs if j.status == JobStatus.FAILED)

    all_papers = papers.list(limit=1000)

    vm = DashboardVM(
        active_tab="dashboard",
        recent_jobs=recent_jobs,
        paper_count=len(all_papers),
        running_count=running,
        completed_count=completed,
        failed_count=failed,
        tabs=TABS,
    )

    return templates.TemplateResponse(
        request,
        "index.html",
        {"vm": vm, "papers": all_papers[:10]},
    )


# ── Workflow detail ────────────────────────────────────────


@router.get("/workflows/{job_id}", response_class=HTMLResponse)
def workflow_detail(
    request: Request,
    job_id: str,
    service=Depends(_get_orchestration_service),
) -> HTMLResponse:
    """Render the workflow detail page with live SSE progress."""
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=404,
            detail=f"Workflow job not found: {job_id}",
        )

    result_kind = None
    if isinstance(job.result, PaperProcessResult):
        result_kind = "paper_process"
    elif isinstance(job.result, AnalysisResult):
        result_kind = "analysis"
    elif job.workflow_type == WorkflowType.PAPER_PROCESS:
        result_kind = "paper_process"
    elif job.workflow_type == WorkflowType.ANALYSIS:
        result_kind = "analysis"

    vm = WorkflowDetailVM(
        active_tab="dashboard",
        job=job,
        tabs=TABS,
        result_kind=result_kind,
    )

    return templates.TemplateResponse(
        request,
        "workflow_detail.html",
        {"vm": vm},
    )


# ── Placeholder tab pages ──────────────────────────────────


def _render_placeholder(
    request: Request,
    active_tab: str,
    title: str,
    subtitle: str,
) -> HTMLResponse:
    vm = SimplePageVM(
        active_tab=active_tab,
        title=title,
        subtitle=subtitle,
        tabs=TABS,
    )
    return templates.TemplateResponse(
        request,
        "placeholder.html",
        {"vm": vm},
    )


# ── Real tab pages ─────────────────────────────────────────


@router.get("/search", response_class=HTMLResponse)
def page_search(request: Request) -> HTMLResponse:
    vm = SearchPageVM(
        active_tab="search",
        title="Search",
        subtitle=(
            "Multi-source paper discovery across arXiv, "
            "OpenAlex, and Semantic Scholar."
        ),
        tabs=TABS,
    )
    return templates.TemplateResponse(
        request,
        "search.html",
        {"vm": vm},
    )


@router.get("/upload", response_class=HTMLResponse)
def page_upload(request: Request) -> HTMLResponse:
    vm = UploadPageVM(
        active_tab="upload",
        title="Upload",
        subtitle="Upload a local PDF into the ScholarMind library.",
        tabs=TABS,
    )
    return templates.TemplateResponse(
        request,
        "upload.html",
        {"vm": vm},
    )


@router.get("/library", response_class=HTMLResponse)
def page_library(
    request: Request,
    papers=Depends(_get_paper_repository),
) -> HTMLResponse:
    all_papers = papers.list(limit=1000)
    vm = LibraryPageVM(
        active_tab="library",
        title="Library",
        subtitle="Papers stored locally in your workspace.",
        tabs=TABS,
        papers=all_papers,
    )
    return templates.TemplateResponse(
        request,
        "library.html",
        {"vm": vm},
    )


@router.get("/analyze", response_class=HTMLResponse)
def page_analyze(
    request: Request,
    paper_id: str | None = Query(default=None),
    papers=Depends(_get_paper_repository),
) -> HTMLResponse:
    all_papers = papers.list(limit=1000)
    vm = AnalyzePageVM(
        active_tab="analyze",
        title="Analyze",
        subtitle=(
            "Grounded QA, summarization, Persian explanation, and code generation."
        ),
        tabs=TABS,
        papers=all_papers,
        preselected_paper_id=paper_id,
    )
    return templates.TemplateResponse(
        request,
        "analyze.html",
        {"vm": vm},
    )


@router.get("/compare", response_class=HTMLResponse)
def page_compare(
    request: Request,
    papers=Depends(_get_paper_repository),
) -> HTMLResponse:
    all_papers = papers.list(limit=1000)
    vm = ComparePageVM(
        active_tab="compare",
        title="Compare",
        subtitle="Structured comparison between two papers.",
        tabs=TABS,
        papers=all_papers,
    )
    return templates.TemplateResponse(
        request,
        "compare.html",
        {"vm": vm},
    )


@router.get("/graph", response_class=HTMLResponse)
def page_graph(
    request: Request,
    paper_id: str | None = Query(default=None),
    papers=Depends(_get_paper_repository),
) -> HTMLResponse:
    all_papers = papers.list(limit=1000)
    node_types = [t.value for t in GraphNodeType]
    relation_types = [t.value for t in GraphRelationType]
    vm = GraphPageVM(
        active_tab="graph",
        title="Graph",
        subtitle="Knowledge graph view of extracted entities and relations.",
        tabs=TABS,
        papers=all_papers,
        preselected_paper_id=paper_id,
        node_types=node_types,
        relation_types=relation_types,
    )
    return templates.TemplateResponse(
        request,
        "graph.html",
        {"vm": vm},
    )


@router.get("/settings", response_class=HTMLResponse)
def page_settings(request: Request) -> HTMLResponse:
    vm = SettingsPageVM(
        active_tab="settings",
        title="Settings",
        subtitle="Provider and model configuration.",
        tabs=TABS,
    )
    return templates.TemplateResponse(
        request,
        "settings.html",
        {"vm": vm},
    )
