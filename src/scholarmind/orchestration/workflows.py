"""Workflow execution logic for paper-process and analysis."""

from __future__ import annotations

from loguru import logger

from scholarmind.analysis.schemas import (
    QARequest,
    SectionSummaryRequest,
    SummaryRequest,
)
from scholarmind.analysis.service import AnalysisService
from scholarmind.codegen.schemas import CodeGenRequest
from scholarmind.graph.service import GraphService
from scholarmind.indexing.service import IndexingService
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.orchestration.schemas import (
    AnalysisResult,
    AnalysisWorkflowRequest,
    ArtifactRefs,
    PaperProcessResult,
    StepStatus,
    WorkflowStep,
)
from scholarmind.orchestration.storage import WorkflowStorage
from scholarmind.parsing.service import ParsingService
from scholarmind.persian.schemas import PersianExplanationRequest, PersianSummaryRequest

# ── Paper-Process Workflow ──────────────────────────────────


class PaperProcessWorkflow:
    """Runs the parse -> index -> build_graph -> finalize pipeline."""

    def __init__(
        self,
        storage: WorkflowStorage,
        paper_repository: PaperRepository,
        parsing_service: ParsingService,
        indexing_service: IndexingService,
        graph_service: GraphService,
    ) -> None:
        self._storage = storage
        self._papers = paper_repository
        self._parsing = parsing_service
        self._indexing = indexing_service
        self._graph = graph_service

    def run(self, job_id: str) -> None:
        """Execute the paper-process pipeline for a queued job."""
        job = self._storage.get_job(job_id)
        if job is None:
            logger.error("paper-process: job not found job_id={}", job_id)
            return

        paper_id = job.paper_id

        result = PaperProcessResult(paper_id=paper_id)
        artifacts = ArtifactRefs()

        self._storage.mark_running(job_id, WorkflowStep.PARSE)

        # ── Step 1: parse ──
        paper_title_for_index = None
        try:
            self._storage.append_event(
                job_id,
                WorkflowStep.PARSE,
                StepStatus.RUNNING,
                "loading paper record",
            )
            self._storage.update_progress(job_id, WorkflowStep.PARSE, 10)

            paper = self._papers.get(paper_id)
            if paper is None:
                raise ValueError(f"paper not found: {paper_id}")
            if not paper.pdf_local_path:
                raise ValueError(f"paper has no local PDF path: {paper_id}")

            paper_title_for_index = paper.title

            from pathlib import Path

            parsed = self._parsing.parse(paper_id, Path(paper.pdf_local_path))
            result.parse_status = StepStatus.COMPLETED
            artifacts.parsed_paper_path = str(paper.pdf_local_path)

            self._storage.append_event(
                job_id,
                WorkflowStep.PARSE,
                StepStatus.COMPLETED,
                f"parsed backend={parsed.parser_backend} pages={parsed.num_pages}",
            )
            self._storage.update_progress(job_id, WorkflowStep.PARSE, 33)
        except Exception as exc:  # noqa: BLE001
            result.parse_status = StepStatus.FAILED
            self._fail(job_id, WorkflowStep.PARSE, result, artifacts, exc)
            return

        # ── Step 2: index ──
        try:
            self._storage.mark_running(job_id, WorkflowStep.INDEX)
            self._storage.append_event(
                job_id,
                WorkflowStep.INDEX,
                StepStatus.RUNNING,
                "chunking and embedding",
            )

            chunks = self._indexing.index_paper(parsed, paper_title=paper_title_for_index)
            result.index_status = StepStatus.COMPLETED
            artifacts.index_stats = {"chunk_count": len(chunks)}

            self._storage.append_event(
                job_id,
                WorkflowStep.INDEX,
                StepStatus.COMPLETED,
                f"indexed chunks={len(chunks)}",
            )
            self._storage.update_progress(job_id, WorkflowStep.INDEX, 66)
        except Exception as exc:  # noqa: BLE001
            result.index_status = StepStatus.FAILED
            self._fail(job_id, WorkflowStep.INDEX, result, artifacts, exc)
            return

        # ── Step 3: build graph ──
        try:
            self._storage.mark_running(job_id, WorkflowStep.BUILD_GRAPH)
            self._storage.append_event(
                job_id,
                WorkflowStep.BUILD_GRAPH,
                StepStatus.RUNNING,
                "extracting entities and relations",
            )

            graph_resp = self._graph.build_graph(paper_id)
            result.graph_status = StepStatus.COMPLETED
            result.node_count = graph_resp.node_count
            result.edge_count = graph_resp.edge_count
            try:
                # Use storage dir if available, fallback to legacy path
                storage_dir = getattr(self._graph, "_storage", None)
                if storage_dir and hasattr(storage_dir, "storage_dir"):
                    artifacts.graph_path = str(storage_dir.storage_dir / f"{paper_id}.json")
                else:
                    artifacts.graph_path = f"data/graphs/{paper_id}.json"
            except Exception:
                artifacts.graph_path = f"data/graphs/{paper_id}.json"

            self._storage.append_event(
                job_id,
                WorkflowStep.BUILD_GRAPH,
                StepStatus.COMPLETED,
                f"graph nodes={graph_resp.node_count} edges={graph_resp.edge_count}",
            )
            self._storage.update_progress(job_id, WorkflowStep.BUILD_GRAPH, 90)
        except Exception as exc:  # noqa: BLE001
            # Graph failure is non-fatal for the overall pipeline; we still
            # finalize with partial success so the paper is usable.
            logger.warning("graph step failed for job_id={}: {}", job_id, exc)
            result.graph_status = StepStatus.FAILED
            self._storage.append_event(
                job_id,
                WorkflowStep.BUILD_GRAPH,
                StepStatus.FAILED,
                f"graph build failed: {exc}",
            )

        # ── Step 4: finalize ──
        self._storage.mark_running(job_id, WorkflowStep.FINALIZE)
        self._storage.append_event(
            job_id,
            WorkflowStep.FINALIZE,
            StepStatus.RUNNING,
            "assembling result payload",
        )
        self._storage.update_progress(job_id, WorkflowStep.FINALIZE, 99)

        result.artifact_refs = artifacts
        result.final_message = self._build_final_message(result)

        self._storage.append_event(
            job_id,
            WorkflowStep.FINALIZE,
            StepStatus.COMPLETED,
            result.final_message,
        )
        self._storage.mark_completed(job_id, result.model_dump(mode="json"))
        logger.info("paper-process completed job_id={}", job_id)

    def _build_final_message(self, result: PaperProcessResult) -> str:
        parts = [
            f"parse={result.parse_status.value}",
            f"index={result.index_status.value}",
            f"graph={result.graph_status.value}",
        ]
        if result.node_count or result.edge_count:
            parts.append(f"nodes={result.node_count}")
            parts.append(f"edges={result.edge_count}")
        return " | ".join(parts)

    def _fail(
        self,
        job_id: str,
        step: WorkflowStep,
        result: PaperProcessResult,
        artifacts: ArtifactRefs,
        exc: Exception,
    ) -> None:
        result.artifact_refs = artifacts
        result.final_message = f"failed at {step.value}: {exc}"
        self._storage.append_event(
            job_id,
            step,
            StepStatus.FAILED,
            str(exc),
        )
        # Persist partial result before marking failed so UI can display it.
        self._storage.mark_completed(job_id, result.model_dump(mode="json"))
        self._storage.mark_failed(job_id, str(exc))
        logger.exception("paper-process failed job_id={} step={}", job_id, step.value)


# ── Analysis Workflow ───────────────────────────────────────


class AnalysisWorkflow:
    """Runs a grounded analysis request as a background workflow."""

    def __init__(
        self,
        storage: WorkflowStorage,
        analysis_service: AnalysisService,
    ) -> None:
        self._storage = storage
        self._analysis = analysis_service

    def run(self, job_id: str) -> None:
        """Execute an analysis workflow for a queued job."""
        job = self._storage.get_job(job_id)
        if job is None:
            logger.error("analysis: job not found job_id={}", job_id)
            return

        # Reload request payload from persisted request_json via storage.
        import json

        from scholarmind.ingestion.storage.db import get_session_factory
        from scholarmind.orchestration.models import WorkflowJobORM

        session_factory = get_session_factory()
        with session_factory() as session:
            row = session.get(WorkflowJobORM, job_id)
            raw_request = json.loads(row.request_json) if row else {}

        try:
            request = AnalysisWorkflowRequest(**raw_request)
        except Exception as exc:  # noqa: BLE001
            self._storage.mark_failed(job_id, f"invalid request payload: {exc}")
            return

        result = AnalysisResult(
            paper_id=request.paper_id,
            analysis_type=request.analysis_type,
            retrieval_mode=request.retrieval_mode,
            top_k=request.top_k,
        )
        artifacts = ArtifactRefs(
            graph_context_used=request.retrieval_mode in ("GRAPH", "HYBRID_GRAPH"),
        )

        self._storage.mark_running(job_id, WorkflowStep.PREPARE_RETRIEVAL)
        self._storage.append_event(
            job_id,
            WorkflowStep.PREPARE_RETRIEVAL,
            StepStatus.COMPLETED,
            f"type={request.analysis_type} mode={request.retrieval_mode} top_k={request.top_k}",
        )
        self._storage.update_progress(job_id, WorkflowStep.PREPARE_RETRIEVAL, 20)

        try:
            self._storage.mark_running(job_id, WorkflowStep.RETRIEVE_CONTEXT)
            self._storage.append_event(
                job_id,
                WorkflowStep.RETRIEVE_CONTEXT,
                StepStatus.RUNNING,
                "retrieving grounded chunks",
            )
            self._storage.update_progress(job_id, WorkflowStep.RETRIEVE_CONTEXT, 40)

            self._storage.mark_running(job_id, WorkflowStep.RUN_ANALYSIS)
            self._storage.append_event(
                job_id,
                WorkflowStep.RUN_ANALYSIS,
                StepStatus.RUNNING,
                f"executing {request.analysis_type}",
            )
            self._storage.update_progress(job_id, WorkflowStep.RUN_ANALYSIS, 70)

            preview, citation_count, chunk_ids = self._dispatch_analysis(request)

            result.result_preview = preview
            result.citation_count = citation_count
            artifacts.source_chunk_ids = chunk_ids

            self._storage.append_event(
                job_id,
                WorkflowStep.RUN_ANALYSIS,
                StepStatus.COMPLETED,
                f"analysis completed citations={citation_count}",
            )
        except Exception as exc:  # noqa: BLE001
            result.artifact_refs = artifacts
            result.final_message = f"failed: {exc}"
            self._storage.append_event(
                job_id,
                WorkflowStep.RUN_ANALYSIS,
                StepStatus.FAILED,
                str(exc),
            )
            self._storage.mark_completed(job_id, result.model_dump(mode="json"))
            self._storage.mark_failed(job_id, str(exc))
            logger.exception("analysis failed job_id={}", job_id)
            return

        # ── finalize ──
        self._storage.mark_running(job_id, WorkflowStep.FINALIZE_ANALYSIS)
        self._storage.append_event(
            job_id,
            WorkflowStep.FINALIZE_ANALYSIS,
            StepStatus.RUNNING,
            "assembling result payload",
        )
        self._storage.update_progress(job_id, WorkflowStep.FINALIZE_ANALYSIS, 95)

        result.artifact_refs = artifacts
        result.final_message = (
            f"{request.analysis_type} completed with {result.citation_count} citations"
        )

        self._storage.append_event(
            job_id,
            WorkflowStep.FINALIZE_ANALYSIS,
            StepStatus.COMPLETED,
            result.final_message,
        )
        self._storage.mark_completed(job_id, result.model_dump(mode="json"))
        logger.info("analysis completed job_id={}", job_id)

    @staticmethod
    def _parse_retrieval_mode(mode_str: str):
        """Parse retrieval_mode string (HYBRID/DENSE/etc) to RetrievalMode enum."""
        from scholarmind.retrieval.schemas import RetrievalMode

        if not mode_str:
            return RetrievalMode.DENSE
        normalized = mode_str.strip().lower()
        # Accept both upper and lower forms, including hybrid_graph
        try:
            return RetrievalMode(normalized)
        except ValueError:
            # Fallback: try uppercase mapping to lowercase
            mapping = {
                "dense": RetrievalMode.DENSE,
                "hybrid": RetrievalMode.HYBRID,
                "graph": RetrievalMode.GRAPH,
                "hybrid_graph": RetrievalMode.HYBRID_GRAPH,
                "hybrid-graph": RetrievalMode.HYBRID_GRAPH,
            }
            return mapping.get(normalized, RetrievalMode.DENSE)

    def _dispatch_analysis(
        self,
        request: AnalysisWorkflowRequest,
    ) -> tuple[str, int, list[str]]:
        """Route to the appropriate AnalysisService method.

        Returns (result_preview, citation_count, source_chunk_ids).
        """
        atype = request.analysis_type.lower()
        retrieval_mode = self._parse_retrieval_mode(request.retrieval_mode)

        if atype == "qa":
            if not request.query:
                raise ValueError("query is required for qa")
            resp = self._analysis.qa(
                QARequest(
                    question=request.query,
                    paper_ids=[request.paper_id],
                    top_k=request.top_k,
                    retrieval_mode=retrieval_mode,
                )
            )
            return (
                self._trim(resp.answer),
                len(resp.citations),
                [c.chunk_id for c in resp.citations],
            )

        if atype == "summarize":
            resp = self._analysis.summarize(
                SummaryRequest(
                    paper_ids=[request.paper_id],
                    top_k=request.top_k,
                    retrieval_mode=retrieval_mode,
                )
            )
            return (
                self._trim(resp.summary),
                len(resp.citations),
                [c.chunk_id for c in resp.citations],
            )

        if atype == "summarize-section":
            if not request.section_title:
                raise ValueError("section_title is required for summarize-section")
            resp = self._analysis.summarize_section(
                SectionSummaryRequest(
                    paper_id=request.paper_id,
                    section_name=request.section_title,
                    top_k=request.top_k,
                    retrieval_mode=retrieval_mode,
                )
            )
            return (
                self._trim(resp.summary),
                len(resp.citations),
                [c.chunk_id for c in resp.citations],
            )

        if atype == "explain-persian":
            if not request.query:
                raise ValueError("query is required for explain-persian")
            style = request.style or "summary"
            resp = self._analysis.explain_persian(
                PersianExplanationRequest(
                    question=request.query,
                    paper_ids=[request.paper_id],
                    top_k=request.top_k,
                    style=style,  # type: ignore[arg-type]
                    retrieval_mode=retrieval_mode,
                )
            )
            return (
                self._trim(resp.explanation),
                len(resp.citations),
                [c.chunk_id for c in resp.citations],
            )

        if atype == "summarize-persian":
            style = request.style or "summary"
            resp = self._analysis.summarize_persian(
                PersianSummaryRequest(
                    paper_ids=[request.paper_id],
                    top_k=request.top_k,
                    style=style,  # type: ignore[arg-type]
                    retrieval_mode=retrieval_mode,
                )
            )
            return (
                self._trim(resp.summary),
                len(resp.citations),
                [c.chunk_id for c in resp.citations],
            )

        if atype == "generate-code":
            style = request.style or "skeleton"
            resp = self._analysis.generate_code(
                CodeGenRequest(
                    paper_id=request.paper_id,
                    instruction=request.query or None,
                    top_k=request.top_k,
                    style=style,  # type: ignore[arg-type]
                    retrieval_mode=retrieval_mode,
                )
            )
            return (
                self._trim(resp.code),
                len(resp.citations),
                [c.chunk_id for c in resp.citations],
            )

        raise ValueError(f"unsupported analysis_type: {request.analysis_type}")

    @staticmethod
    def _trim(text: str, limit: int = 400) -> str:
        if len(text) <= limit:
            return text
        return text[:limit].rstrip() + "..."
