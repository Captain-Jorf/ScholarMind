"""Unit tests for the Qdrant local vector store."""

from scholarmind.indexing.backends.qdrant_store import QdrantStore
from scholarmind.indexing.embedder import FakeEmbedder
from scholarmind.indexing.schemas import Chunk


def _make_chunk(paper_id: str, text: str, position: int = 0) -> Chunk:
    return Chunk(
        paper_id=paper_id,
        section_name="method",
        section_index=0,
        page_number=1,
        position=position,
        text=text,
    )


def test_upsert_and_stats():
    embedder = FakeEmbedder()
    store = QdrantStore(vector_size=embedder.dim)
    chunks = [_make_chunk("paper-1", "hello", 0), _make_chunk("paper-1", "world", 1)]
    vectors = embedder.encode([c.text for c in chunks])
    store.upsert(chunks, vectors)

    stats = store.stats()
    assert stats.num_vectors >= 2
    assert stats.num_papers >= 1
    store.close()


def test_delete_paper_reduces_count():
    embedder = FakeEmbedder()
    store = QdrantStore(vector_size=embedder.dim)
    chunks = [_make_chunk("paper-2", "one"), _make_chunk("paper-3", "two")]
    vectors = embedder.encode([c.text for c in chunks])
    store.upsert(chunks, vectors)

    store.delete_paper("paper-2")
    stats = store.stats()
    assert stats.num_papers == 1
    store.close()