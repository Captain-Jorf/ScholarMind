"""Synthetic QA pair generator for evaluation."""

from __future__ import annotations

import re

from scholarmind.evaluation.schemas import QAPair
from scholarmind.indexing.schemas import Chunk
from scholarmind.parsing.schemas import ParsedPaper

_QUESTION_TEMPLATES = {
    "introduction": "What is the main problem or motivation of this paper?",
    "abstract": "What is this paper about?",
    "method": "What method or approach does this paper propose?",
    "methods": "What method or approach does this paper propose?",
    "methodology": "What methodology is used in this paper?",
    "approach": "What is the proposed approach?",
    "experiments": "How are the experiments designed?",
    "results": "What are the main results reported in this paper?",
    "evaluation": "How is the proposed method evaluated?",
    "discussion": "What are the key findings discussed?",
    "conclusion": "What are the main conclusions of this paper?",
    "conclusions": "What are the main conclusions of this paper?",
    "related work": "What prior work is discussed?",
    "background": "What background is provided in this paper?",
}

_DEFAULT_QUESTION = "What does this section describe?"

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _question_for_section(section_name: str) -> str:
    key = section_name.strip().lower()
    return _QUESTION_TEMPLATES.get(key, _DEFAULT_QUESTION)


def _slugify(text: str, max_len: int = 32) -> str:
    tokens = _TOKEN_RE.findall(text.lower())
    slug = "-".join(tokens)
    return slug[:max_len] if slug else "qa"


def generate_qa_pairs(
    paper: ParsedPaper,
    chunks: list[Chunk],
    max_pairs: int = 5,
) -> list[QAPair]:
    """
    Generate synthetic QA pairs from a parsed paper and its chunks.

    Strategy:
      - One question per section (up to max_pairs).
      - Relevant chunk IDs = all chunks belonging to that section.
      - Question comes from the section-name template.
    """
    if max_pairs <= 0:
        return []

    if not paper.sections:
        return []

    chunks_by_section: dict[str, list[str]] = {}
    for chunk in chunks:
        if chunk.paper_id != paper.paper_id:
            continue
        chunks_by_section.setdefault(chunk.section_name, []).append(chunk.chunk_id)

    pairs: list[QAPair] = []
    for section in paper.sections:
        relevant = chunks_by_section.get(section.section_name, [])
        if not relevant:
            continue

        question = _question_for_section(section.section_name)
        qa_id = f"syn-{paper.paper_id}-{_slugify(section.section_name)}"

        pairs.append(
            QAPair(
                qa_id=qa_id,
                question=question,
                paper_id=paper.paper_id,
                relevant_chunk_ids=relevant,
                source="synthetic",
            )
        )

        if len(pairs) >= max_pairs:
            break

    return pairs