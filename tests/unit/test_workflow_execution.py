"""Unit tests for paper-process and analysis workflow execution."""

from __future__ import annotations

from unittest.mock import MagicMock

from scholarmind.analysis.schemas import (
    QAResponse,
    SummaryResponse,
)
from scholarmind.codegen.schemas import CodeGenResponse
from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.graph.schemas import GraphBuildResponse
from scholarmind.orchestration.schemas import (
    AnalysisWorkflowRequest,
    JobStatus,
    PaperProcessRequest,
    StepStatus,
    WorkflowType,
)
from scholarmind.orchestration.storage import WorkflowStorage
from scholarmind.orchestration.workflows import (
    AnalysisWorkflow,
    PaperProcessWorkflow,
)
from scholarmind.persian.schemas import PersianExplanationResponse
from scholarmind.retrieval.schemas import Citation


def _make_paper(paper_id: str, pdf_path: str | None = "/tmp/fake.pdf") -> Paper:
    return Paper(
        id=paper_id,
        source=PaperSource.UPLOAD,
        source_id=paper_id,
        title="Test Paper",
        authors=["Alice"],
        year=2024,
        abstract="",
        url_landing="",
        url_pdf=None,
        is_open_access=False,
        pdf_local_path=pdf_path,
        status=PaperStatus.DOWNLOADED,
    )


def _make_citation(chunk_id: str = "c1") -> Citation:
    return Citation(
        chunk_id=chunk_id,
        paper_id="p1",
        paper_title="T",
        section_name="intro",
        page_number=1,
    )


def _seed_paper_process_job(storage: WorkflowStorage, paper_id: str = "p1") -> str:
    job = storage.create_job(
        job_id="job-pp",
        workflow_type=WorkflowType.PAPER_PROCESS,
        paper_id=paper_id,
        request_payload=PaperProcessRequest(paper_id=paper_id).model_dump(),
    )
    return job.job_id


def _seed_analysis_job(
    storage: WorkflowStorage,
    request: AnalysisWorkflowRequest,
) -> str:
    job = storage.create_job(
        job_id="job-an",
        workflow_type=WorkflowType.ANALYSIS,
        paper_id=request.paper_id,
        request_payload=request.model_dump(),
    )
    return job.job_id


# ── PaperProcessWorkflow ──────────────────────────────────


class TestPaperProcessWorkflow:
    def test_happy_path(self):
        storage = WorkflowStorage()

        papers = MagicMock()
        papers.get.return_value = _make_paper("p1")

        parsing = MagicMock()
        parsed_paper = MagicMock()
        parsed_paper.parser_backend = "fake"
        parsed_paper.num_pages = 5
        parsing.parse.return_value = parsed_paper

        indexing = MagicMock()
        indexing.index_paper.return_value = [MagicMock(), MagicMock(), MagicMock()]

        graph = MagicMock()
        graph.build_graph.return_value = GraphBuildResponse(
            paper_id="p1",
            node_count=4,
            edge_count=3,
            supporting_chunk_ids=[],
        )

        wf = PaperProcessWorkflow(
            storage=storage,
            paper_repository=papers,
            parsing_service=parsing,
            indexing_service=indexing,
            graph_service=graph,
        )

        job_id = _seed_paper_process_job(storage)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.COMPLETED
        assert job.progress_percent == 100
        assert job.result is not None
        assert job.result.parse_status == StepStatus.COMPLETED
        assert job.result.index_status == StepStatus.COMPLETED
        assert job.result.graph_status == StepStatus.COMPLETED
        assert job.result.node_count == 4
        assert job.result.edge_count == 3

    def test_parse_failure_is_fatal(self):
        storage = WorkflowStorage()

        papers = MagicMock()
        papers.get.return_value = _make_paper("p1")

        parsing = MagicMock()
        parsing.parse.side_effect = RuntimeError("bad pdf")

        wf = PaperProcessWorkflow(
            storage=storage,
            paper_repository=papers,
            parsing_service=parsing,
            indexing_service=MagicMock(),
            graph_service=MagicMock(),
        )

        job_id = _seed_paper_process_job(storage)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.FAILED
        assert "bad pdf" in (job.error_message or "")
        assert job.result is not None
        assert job.result.parse_status == StepStatus.FAILED

    def test_missing_paper_fails(self):
        storage = WorkflowStorage()

        papers = MagicMock()
        papers.get.return_value = None

        wf = PaperProcessWorkflow(
            storage=storage,
            paper_repository=papers,
            parsing_service=MagicMock(),
            indexing_service=MagicMock(),
            graph_service=MagicMock(),
        )

        job_id = _seed_paper_process_job(storage)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.FAILED
        assert "paper not found" in (job.error_message or "").lower()

    def test_missing_pdf_path_fails(self):
        storage = WorkflowStorage()

        papers = MagicMock()
        papers.get.return_value = _make_paper("p1", pdf_path=None)

        wf = PaperProcessWorkflow(
            storage=storage,
            paper_repository=papers,
            parsing_service=MagicMock(),
            indexing_service=MagicMock(),
            graph_service=MagicMock(),
        )

        job_id = _seed_paper_process_job(storage)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.FAILED
        assert "pdf" in (job.error_message or "").lower()

    def test_index_failure_is_fatal(self):
        storage = WorkflowStorage()

        papers = MagicMock()
        papers.get.return_value = _make_paper("p1")

        parsing = MagicMock()
        parsed_paper = MagicMock()
        parsed_paper.parser_backend = "fake"
        parsed_paper.num_pages = 2
        parsing.parse.return_value = parsed_paper

        indexing = MagicMock()
        indexing.index_paper.side_effect = RuntimeError("qdrant down")

        wf = PaperProcessWorkflow(
            storage=storage,
            paper_repository=papers,
            parsing_service=parsing,
            indexing_service=indexing,
            graph_service=MagicMock(),
        )

        job_id = _seed_paper_process_job(storage)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.FAILED
        assert job.result.parse_status == StepStatus.COMPLETED
        assert job.result.index_status == StepStatus.FAILED

    def test_graph_failure_is_non_fatal(self):
        storage = WorkflowStorage()

        papers = MagicMock()
        papers.get.return_value = _make_paper("p1")

        parsing = MagicMock()
        parsed_paper = MagicMock()
        parsed_paper.parser_backend = "fake"
        parsed_paper.num_pages = 2
        parsing.parse.return_value = parsed_paper

        indexing = MagicMock()
        indexing.index_paper.return_value = [MagicMock()]

        graph = MagicMock()
        graph.build_graph.side_effect = RuntimeError("graph oops")

        wf = PaperProcessWorkflow(
            storage=storage,
            paper_repository=papers,
            parsing_service=parsing,
            indexing_service=indexing,
            graph_service=graph,
        )

        job_id = _seed_paper_process_job(storage)
        wf.run(job_id)

        job = storage.get_job(job_id)
        # Graph failure does NOT fail the whole job.
        assert job.status == JobStatus.COMPLETED
        assert job.result.parse_status == StepStatus.COMPLETED
        assert job.result.index_status == StepStatus.COMPLETED
        assert job.result.graph_status == StepStatus.FAILED
        assert job.result.node_count == 0

    def test_missing_job_id_returns_silently(self):
        storage = WorkflowStorage()
        wf = PaperProcessWorkflow(
            storage=storage,
            paper_repository=MagicMock(),
            parsing_service=MagicMock(),
            indexing_service=MagicMock(),
            graph_service=MagicMock(),
        )
        # Should not raise.
        wf.run("does-not-exist")


# ── AnalysisWorkflow ──────────────────────────────────────


class TestAnalysisWorkflow:
    def _make_analysis_service(self):
        """A MagicMock AnalysisService with default happy-path responses."""
        svc = MagicMock()
        svc.qa.return_value = QAResponse(
            question="q",
            answer="an answer",
            citations=[_make_citation("c1"), _make_citation("c2")],
        )
        svc.summarize.return_value = SummaryResponse(
            summary="a summary",
            citations=[_make_citation("c1")],
        )
        svc.summarize_section.return_value = SummaryResponse(
            summary="section summary",
            citations=[_make_citation("c1")],
        )
        svc.explain_persian.return_value = PersianExplanationResponse(
            question="q",
            explanation="یک توضیح",
            citations=[_make_citation("c1")],
        )
        svc.generate_code.return_value = CodeGenResponse(
            paper_id="p1",
            code="print('hi')",
            citations=[_make_citation("c1")],
        )
        return svc

    def test_qa_happy_path(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        req = AnalysisWorkflowRequest(
            paper_id="p1", analysis_type="qa", query="what?"
        )
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.COMPLETED
        assert job.progress_percent == 100
        assert job.result.citation_count == 2
        assert "answer" in job.result.result_preview
        svc.qa.assert_called_once()

    def test_summarize_dispatches(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        req = AnalysisWorkflowRequest(paper_id="p1", analysis_type="summarize")
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.COMPLETED
        svc.summarize.assert_called_once()

    def test_summarize_section_requires_section_title(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        req = AnalysisWorkflowRequest(
            paper_id="p1", analysis_type="summarize-section"
        )
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.FAILED
        assert "section_title" in (job.error_message or "")

    def test_summarize_section_happy_path(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        req = AnalysisWorkflowRequest(
            paper_id="p1",
            analysis_type="summarize-section",
            section_title="method",
        )
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.COMPLETED
        svc.summarize_section.assert_called_once()

    def test_explain_persian_dispatches(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        req = AnalysisWorkflowRequest(
            paper_id="p1",
            analysis_type="explain-persian",
            query="explain X",
            style="summary",
        )
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.COMPLETED
        svc.explain_persian.assert_called_once()

    def test_generate_code_dispatches(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        req = AnalysisWorkflowRequest(
            paper_id="p1",
            analysis_type="generate-code",
            query="implement method",
            style="skeleton",
        )
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.COMPLETED
        svc.generate_code.assert_called_once()

    def test_service_exception_marks_failed(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        svc.qa.side_effect = RuntimeError("llm down")
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        # NOTE: query must be non-empty so QARequest validation passes
        # and we actually reach the mocked svc.qa() call.
        req = AnalysisWorkflowRequest(
            paper_id="p1", analysis_type="qa", query="what?"
        )
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.status == JobStatus.FAILED
        assert "llm down" in (job.error_message or "")

    def test_graph_context_used_flag(self):
        storage = WorkflowStorage()
        svc = self._make_analysis_service()
        wf = AnalysisWorkflow(storage=storage, analysis_service=svc)

        req = AnalysisWorkflowRequest(
            paper_id="p1",
            analysis_type="qa",
            query="anything",
            retrieval_mode="HYBRID_GRAPH",
        )
        job_id = _seed_analysis_job(storage, req)
        wf.run(job_id)

        job = storage.get_job(job_id)
        assert job.result.artifact_refs.graph_context_used is True

    def test_missing_job_id_returns_silently(self):
        storage = WorkflowStorage()
        wf = AnalysisWorkflow(
            storage=storage,
            analysis_service=self._make_analysis_service(),
        )
        wf.run("does-not-exist")
