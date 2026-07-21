"""Integration tests for /indexing endpoints using the fake embedder."""

from __future__ import annotations


def _upload_parse(client, minimal_pdf_bytes):
    files = {"file": ("paper.pdf", minimal_pdf_bytes, "application/pdf")}
    up = client.post("/library/upload", files=files)
    assert up.status_code == 200
    paper = up.json()
    parsed = client.post(f"/parsing/parse/{paper['id']}")
    assert parsed.status_code == 200
    return paper


def test_index_paper_produces_chunks(client, minimal_pdf_bytes):
    paper = _upload_parse(client, minimal_pdf_bytes)
    resp = client.post(f"/indexing/index/{paper['id']}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "indexed"
    assert body["num_chunks"] >= 1


def test_index_missing_parsed_returns_404(client):
    resp = client.post("/indexing/index/nope")
    assert resp.status_code == 404


def test_stats_endpoint(client, minimal_pdf_bytes):
    paper = _upload_parse(client, minimal_pdf_bytes)
    client.post(f"/indexing/index/{paper['id']}")
    resp = client.get("/indexing/stats")
    assert resp.status_code == 200
    body = resp.json()
    assert body["num_vectors"] >= 1


def test_delete_from_index(client, minimal_pdf_bytes):
    paper = _upload_parse(client, minimal_pdf_bytes)
    client.post(f"/indexing/index/{paper['id']}")
    resp = client.delete(f"/indexing/{paper['id']}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "removed"