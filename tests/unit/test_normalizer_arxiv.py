"""Unit tests for the arXiv connector parser."""

from scholarmind.discovery.connectors.arxiv import ArxivConnector

SAMPLE_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2301.12345v1</id>
    <title>Attention Is All You Need</title>
    <summary>We propose the Transformer.</summary>
    <published>2017-06-12T00:00:00Z</published>
    <author><name>Ashish Vaswani</name></author>
    <author><name>Noam Shazeer</name></author>
    <link href="http://arxiv.org/pdf/2301.12345v1" type="application/pdf" title="pdf"/>
  </entry>
</feed>
"""


def test_arxiv_parser_extracts_paper():
    conn = ArxivConnector()
    papers = conn._parse(SAMPLE_ATOM)
    assert len(papers) == 1
    p = papers[0]
    assert p.title == "Attention Is All You Need"
    assert p.arxiv_id == "2301.12345"
    assert "Ashish Vaswani" in p.authors
    assert p.year == 2017
    assert p.url_pdf is not None
    assert "arxiv.org/pdf/2301.12345" in p.url_pdf
    assert p.is_open_access is True


def test_arxiv_parser_falls_back_to_constructed_pdf_url():
    minimal_atom = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2202.00001v2</id>
    <title>Minimal Paper</title>
    <summary>Body.</summary>
    <published>2022-01-01T00:00:00Z</published>
    <author><name>Test Author</name></author>
  </entry>
</feed>
"""
    conn = ArxivConnector()
    papers = conn._parse(minimal_atom)
    assert len(papers) == 1
    p = papers[0]
    assert p.url_pdf == "https://arxiv.org/pdf/2202.00001.pdf"