"""Unit tests for the BM25 sparse store."""

from scholarmind.indexing.backends.bm25_store import BM25Store
from scholarmind.indexing.schemas import Chunk


def _chunk(paper_id: str, text: str, position: int = 0) -> Chunk:
    return Chunk(
        paper_id=paper_id,
        section_name="method",
        section_index=0,
        page_number=1,
        position=position,
        text=text,
    )


def test_upsert_and_count():
    store = BM25Store()
    store.upsert([_chunk("p1", "attention is all you need")])
    assert store.num_chunks() == 1
    assert store.num_papers() == 1


def test_delete_paper_removes_all_its_chunks():
    store = BM25Store()
    store.upsert(
        [
            _chunk("p1", "first", 0),
            _chunk("p1", "second", 1),
            _chunk("p2", "another", 0),
        ]
    )
    store.delete_paper("p1")
    remaining = store.all_chunks()
    assert len(remaining) == 1
    assert remaining[0].paper_id == "p2"


def test_survives_reload():
    store = BM25Store()
    store.upsert([_chunk("p1", "persisted chunk")])
    reloaded = BM25Store()
    assert reloaded.num_chunks() == 1