from __future__ import annotations

import textwrap


def wrap_paragraph(paragraph_text: str, width: int = 85) -> list[str]:
    cleaned = " ".join(paragraph_text.strip().split())
    if not cleaned:
        return []
    return textwrap.wrap(cleaned, width=width, break_long_words=False, break_on_hyphens=False)


def wrap_paragraphs(paragraphs: list[str], width: int = 85) -> list[list[str]]:
    result: list[list[str]] = []
    for p in paragraphs:
        wrapped = wrap_paragraph(p, width=width)
        if wrapped:
            result.append(wrapped)
    return result
