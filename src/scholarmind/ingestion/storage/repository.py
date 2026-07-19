"""Repository layer for the papers table."""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select

from scholarmind.discovery.schemas import Paper, PaperSource, PaperStatus
from scholarmind.ingestion.errors import StorageError
from scholarmind.ingestion.storage.db import get_session_factory
from scholarmind.ingestion.storage.models import PaperORM


class PaperRepository:
    """CRUD operations for papers persisted in SQLite."""

    def add(self, paper: Paper) -> Paper:
        """Insert or replace a paper record."""
        session_factory = get_session_factory()
        with session_factory() as session:
            existing = session.get(PaperORM, paper.id)
            if existing is None:
                orm = _to_orm(paper)
                session.add(orm)
            else:
                _apply_updates(existing, paper)
            session.commit()
        return paper

    def get(self, paper_id: str) -> Paper | None:
        """Fetch a single paper by ID, or None if not found."""
        session_factory = get_session_factory()
        with session_factory() as session:
            orm = session.get(PaperORM, paper_id)
            return _from_orm(orm) if orm else None

    def list(self, limit: int = 100) -> list[Paper]:
        """List papers, most recently updated first."""
        session_factory = get_session_factory()
        with session_factory() as session:
            stmt = (
                select(PaperORM)
                .order_by(PaperORM.updated_at.desc())
                .limit(limit)
            )
            return [_from_orm(row) for row in session.scalars(stmt)]

    def delete(self, paper_id: str) -> bool:
        """Delete a paper by ID. Returns True if deleted."""
        session_factory = get_session_factory()
        with session_factory() as session:
            orm = session.get(PaperORM, paper_id)
            if orm is None:
                return False
            session.delete(orm)
            session.commit()
        return True

    def update_local_path(self, paper_id: str, local_path: str) -> Paper:
        """Update the PDF path and mark status accordingly."""
        session_factory = get_session_factory()
        with session_factory() as session:
            orm = session.get(PaperORM, paper_id)
            if orm is None:
                raise StorageError(f"Paper {paper_id} not found")
            orm.pdf_local_path = local_path
            if orm.status == PaperStatus.DISCOVERED.value:
                orm.status = PaperStatus.DOWNLOADED.value
            orm.updated_at = datetime.utcnow()
            session.commit()
            return _from_orm(orm)


def _to_orm(paper: Paper) -> PaperORM:
    return PaperORM(
        id=paper.id,
        source=paper.source.value,
        source_id=paper.source_id,
        doi=paper.doi,
        arxiv_id=paper.arxiv_id,
        title=paper.title,
        authors_json=json.dumps(paper.authors, ensure_ascii=False),
        year=paper.year,
        venue=paper.venue,
        abstract=paper.abstract,
        citation_count=paper.citation_count,
        url_landing=paper.url_landing,
        url_pdf=paper.url_pdf,
        is_open_access=1 if paper.is_open_access else 0,
        pdf_local_path=paper.pdf_local_path,
        status=paper.status.value,
        created_at=paper.created_at,
        updated_at=paper.updated_at,
    )


def _apply_updates(orm: PaperORM, paper: Paper) -> None:
    orm.source = paper.source.value
    orm.source_id = paper.source_id
    orm.doi = paper.doi
    orm.arxiv_id = paper.arxiv_id
    orm.title = paper.title
    orm.authors_json = json.dumps(paper.authors, ensure_ascii=False)
    orm.year = paper.year
    orm.venue = paper.venue
    orm.abstract = paper.abstract
    orm.citation_count = paper.citation_count
    orm.url_landing = paper.url_landing
    orm.url_pdf = paper.url_pdf
    orm.is_open_access = 1 if paper.is_open_access else 0
    orm.pdf_local_path = paper.pdf_local_path
    orm.status = paper.status.value
    orm.updated_at = datetime.utcnow()


def _from_orm(orm: PaperORM) -> Paper:
    return Paper(
        id=orm.id,
        source=PaperSource(orm.source),
        source_id=orm.source_id or "",
        doi=orm.doi,
        arxiv_id=orm.arxiv_id,
        title=orm.title,
        authors=json.loads(orm.authors_json or "[]"),
        year=orm.year,
        venue=orm.venue,
        abstract=orm.abstract or "",
        citation_count=orm.citation_count,
        url_landing=orm.url_landing or "",
        url_pdf=orm.url_pdf,
        is_open_access=bool(orm.is_open_access),
        pdf_local_path=orm.pdf_local_path,
        status=PaperStatus(orm.status),
        created_at=orm.created_at,
        updated_at=orm.updated_at,
    )