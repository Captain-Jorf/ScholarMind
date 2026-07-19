"""Unit tests for the OpenAlex connector parser."""

from scholarmind.discovery.connectors.openalex import OpenAlexConnector

SAMPLE = {
    "results": [
        {
            "id": "https://openalex.org/W12345",
            "doi": "https://doi.org/10.1000/xyz",
            "title": "Deep Residual Learning for Image Recognition",
            "publication_year": 2016,
            "cited_by_count": 100000,
            "abstract_inverted_index": {
                "Deep": [0],
                "residual": [1],
                "learning": [2],
            },
            "authorships": [
                {"author": {"display_name": "Kaiming He"}},
                {"author": {"display_name": "Xiangyu Zhang"}},
            ],
            "open_access": {
                "is_oa": True,
                "oa_url": "https://arxiv.org/pdf/1512.03385.pdf",
            },
            "primary_location": {
                "landing_page_url": "https://openalex.org/W12345",
                "source": {"display_name": "CVPR"},
            },
        }
    ]
}


def test_openalex_parser_extracts_paper():
    conn = OpenAlexConnector()
    papers = conn._parse(SAMPLE)
    assert len(papers) == 1
    p = papers[0]
    assert p.title.startswith("Deep Residual")
    assert p.year == 2016
    assert p.citation_count == 100000
    assert p.is_open_access is True
    assert "Kaiming He" in p.authors
    assert p.venue == "CVPR"
    assert p.abstract.startswith("Deep")


def test_openalex_parser_handles_empty_results():
    conn = OpenAlexConnector()
    papers = conn._parse({"results": []})
    assert papers == []