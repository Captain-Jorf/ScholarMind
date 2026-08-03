"""View-models for UI rendering."""

from __future__ import annotations

from dataclasses import dataclass

from scholarmind.orchestration.schemas import JobResponse


@dataclass
class TabDefinition:
    """One tab in the top navigation."""

    key: str
    label: str
    href: str


TABS: list[TabDefinition] = [
    TabDefinition(key="dashboard", label="Dashboard", href="/ui"),
    TabDefinition(key="search", label="Search", href="/ui/search"),
    TabDefinition(key="upload", label="Upload", href="/ui/upload"),
    TabDefinition(key="library", label="Library", href="/ui/library"),
    TabDefinition(key="analyze", label="Analyze", href="/ui/analyze"),
    TabDefinition(key="compare", label="Compare", href="/ui/compare"),
    TabDefinition(key="graph", label="Graph", href="/ui/graph"),
    TabDefinition(key="settings", label="Settings", href="/ui/settings"),
]


@dataclass
class DashboardVM:
    """Data for the dashboard page."""

    active_tab: str
    recent_jobs: list[JobResponse]
    paper_count: int
    running_count: int
    completed_count: int
    failed_count: int
    tabs: list[TabDefinition]


@dataclass
class WorkflowDetailVM:
    """Data for the workflow detail page."""

    active_tab: str
    job: JobResponse
    tabs: list[TabDefinition]
    result_kind: str | None  # "paper_process" | "analysis" | None


@dataclass
class SimplePageVM:
    """Data for placeholder tab pages (search/upload/library/etc.)."""

    active_tab: str
    title: str
    subtitle: str
    tabs: list[TabDefinition]
