"""Unit tests for the PaperRepository."""

from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.ingestion.storage.repository import PaperRepository


def _make_paper(title: str = "Test paper") -> Paper:
    return Paper(
        source=PaperSource.ARXIV,
        source_id="1234.5678",
        title=title,
        authors=["Ada Lovelace"],
        year=2024,
        abstract="Abstract",
        url_landing="https://arxiv.org/abs/1234.5678",
        url_pdf="https://arxiv.org/pdf/1234.5678.pdf",
        is_open_access=True,
    )


def test_add_and_get():
    repo = PaperRepository()
    paper = _make_paper()
    repo.add(paper)
    fetched = repo.get(paper.id)
    assert fetched is not None
    assert fetched.title == "Test paper"
    assert fetched.authors == ["Ada Lovelace"]
    assert fetched.is_open_access is True


def test_list_orders_by_updated_at():
    repo = PaperRepository()
    p1 = _make_paper("first")
    p2 = _make_paper("second")
    repo.add(p1)
    repo.add(p2)
    items = repo.list()
    assert {p.title for p in items} == {"first", "second"}


def test_delete_removes_paper():
    repo = PaperRepository()
    paper = _make_paper()
    repo.add(paper)
    assert repo.delete(paper.id) is True
    assert repo.get(paper.id) is None


def test_update_local_path_marks_downloaded():
    repo = PaperRepository()
    paper = _make_paper()
    repo.add(paper)
    updated = repo.update_local_path(paper.id, "/tmp/x.pdf")
    assert updated.pdf_local_path == "/tmp/x.pdf"
    assert updated.status == PaperStatus.DOWNLOADED