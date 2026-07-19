"""Integration tests for the /library endpoints."""

from __future__ import annotations


def _upload(client, minimal_pdf_bytes, name: str = "paper.pdf"):
    files = {"file": (name, minimal_pdf_bytes, "application/pdf")}
    resp = client.post("/library/upload", files=files)
    assert resp.status_code == 200
    return resp.json()


def test_list_and_get_paper(client, minimal_pdf_bytes):
    created = _upload(client, minimal_pdf_bytes)
    listing = client.get("/library/papers").json()
    assert any(p["id"] == created["id"] for p in listing)

    fetched = client.get(f"/library/papers/{created['id']}").json()
    assert fetched["id"] == created["id"]


def test_delete_paper(client, minimal_pdf_bytes):
    created = _upload(client, minimal_pdf_bytes)
    resp = client.delete(f"/library/papers/{created['id']}")
    assert resp.status_code == 200
    resp2 = client.get(f"/library/papers/{created['id']}")
    assert resp2.status_code == 404


def test_get_missing_paper_returns_404(client):
    resp = client.get("/library/papers/does-not-exist")
    assert resp.status_code == 404