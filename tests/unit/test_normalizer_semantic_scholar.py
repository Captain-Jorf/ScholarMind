"""Unit tests for the Semantic Scholar connector parser."""

from scholarmind.discovery.connectors.semantic_scholar import SemanticScholarConnector

SAMPLE = {
    "data": [
        {
            "paperId": "abc123",
            "title": "BERT: Pre-training of Deep Bidirectional Transformers",
            "abstract": "We introduce BERT.",
            "year": 2018,
            "authors": [{"name": "Jacob Devlin"}, {"name": "Ming-Wei Chang"}],
            "externalIds": {"DOI": "10.18653/v1/N19-1423", "ArXiv": "1810.04805"},
            "citationCount": 90000,
            "venue": "NAACL",
            "url": "https://www.semanticscholar.org/paper/abc123",
            "openAccessPdf": {"url": "https://arxiv.org/pdf/1810.04805.pdf"},
        }
    ]
}


def test_s2_parser_extracts_paper():
    conn = SemanticScholarConnector()
    papers = conn._parse(SAMPLE)
    assert len(papers) == 1
    p = papers[0]
    assert p.arxiv_id == "1810.04805"
    assert p.doi == "10.18653/v1/n19-1423"
    assert p.citation_count == 90000
    assert p.is_open_access is True
    assert p.venue == "NAACL"


def test_s2_parser_handles_missing_data():
    conn = SemanticScholarConnector()
    papers = conn._parse({})
    assert papers == []