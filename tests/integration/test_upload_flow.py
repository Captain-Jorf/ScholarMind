"""Integration tests for the /library/upload endpoint."""

from __future__ import annotations


def test_upload_creates_paper(client, minimal_pdf_bytes):
    files = {"file": ("hello.pdf", minimal_pdf_bytes, "application/pdf")}
    resp = client.post("/library/upload", files=files)
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "upload"
    assert body["title"] == "hello"
    assert body["status"] == "uploaded"


def test_upload_rejects_non_pdf(client):
    files = {"file": ("bad.pdf", b"not a pdf", "application/pdf")}
    resp = client.post("/library/upload", files=files)
    assert resp.status_code == 400