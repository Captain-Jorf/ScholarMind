"""Layout cleanup: fix broken lines, drop repeating headers/footers."""

from __future__ import annotations

import re
from collections import Counter

from scholarmind.parsing.schemas import ParsedPage


def clean_pages(pages: list[ParsedPage]) -> list[ParsedPage]:
    """Return a cleaned copy of the input pages."""
    if not pages:
        return []

    repeats = _find_repeating_lines(pages)
    cleaned: list[ParsedPage] = []
    for page in pages:
        text = _drop_repeats(page.text, repeats)
        text = _normalize_whitespace(text)
        text = _fix_hyphenation(text)
        cleaned.append(ParsedPage(page_number=page.page_number, text=text))
    return cleaned


def _find_repeating_lines(pages: list[ParsedPage], min_repeat_ratio: float = 0.5) -> set[str]:
    """Return short lines that appear on most pages (likely headers/footers)."""
    counter: Counter[str] = Counter()
    for page in pages:
        seen_on_page = set()
        for raw_line in page.text.splitlines():
            line = raw_line.strip()
            if 3 < len(line) < 120 and line not in seen_on_page:
                counter[line] += 1
                seen_on_page.add(line)
    threshold = max(2, int(len(pages) * min_repeat_ratio))
    return {line for line, count in counter.items() if count >= threshold}


def _drop_repeats(text: str, repeats: set[str]) -> str:
    if not repeats:
        return text
    kept = [line for line in text.splitlines() if line.strip() not in repeats]
    return "\n".join(kept)


def _normalize_whitespace(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _fix_hyphenation(text: str) -> str:
    # Common PDF artifact: word broken across lines with a trailing hyphen.
    return re.sub(r"([A-Za-z])-\n([A-Za-z])", r"\1\2", text)