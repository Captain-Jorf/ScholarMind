"""Integration tests for /parsing endpoints using a real minimal PDF."""

from __future__ import annotations


def _upload(client, minimal_pdf_bytes, name: str = "paper.pdf"):
    files = {"file": (name, minimal_pdf_bytes, "application/pdf")}
    resp = client.post("/library/upload", files=files)
    assert resp.status_code == 200
    return resp.json()


def test_parse_uploaded_pdf_succeeds(client, minimal_pdf_bytes):
    paper = _upload(client, minimal_pdf_bytes)
    resp = client.post(f"/parsing/parse/{paper['id']}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "parsed"
    assert body["num_pages"] >= 1


def test_get_parsed_returns_json(client, minimal_pdf_bytes):
    paper = _upload(client, minimal_pdf_bytes)
    client.post(f"/parsing/parse/{paper['id']}")
    resp = client.get(f"/parsing/{paper['id']}")
    assert resp.status_code == 200
    assert resp.json()["paper_id"] == paper["id"]


def test_parse_missing_paper_returns_404(client):
    resp = client.post("/parsing/parse/does-not-exist")
    assert resp.status_code == 404


def test_get_parsed_missing_returns_404(client):
    resp = client.get("/parsing/does-not-exist")
    assert resp.status_code == 404