"""Draw the pages from which the benchmark questions are written.

A fixed seed chooses the pages, so that the evidence is not where a retriever happens to do well.
The text comes from PyMuPDF (development only, ADR-008), not from the engine under test.

    cd research && ../.venv/bin/python -m retrieval.draw_pages DOCUMENT [...]
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pymupdf

CORPUS = Path(__file__).resolve().parents[2] / ".cache" / "corpus"
_MIN_CHARS = 900
_WINDOW = 2600


def draw(name: str, count: int = 5) -> list[tuple[int, str]]:
    path = next(CORPUS.rglob(f"{name}.pdf"))
    with pymupdf.open(path) as pdf:
        texts = {number: page.get_text() for number, page in enumerate(pdf, 1)}
    usable = [number for number, text in texts.items() if len(text) >= _MIN_CHARS]
    chooser = random.Random(f"tokenless-{name}")  # noqa: S311 - reproducible sample
    pages = sorted(chooser.sample(usable, min(count, len(usable))))
    result = []
    for number in pages:
        text = texts[number]
        start = chooser.randrange(max(1, len(text) - _WINDOW))
        start = text.rfind("\n", 0, start + 1) + 1
        result.append((number, text[start : start + _WINDOW]))
    return result


if __name__ == "__main__":
    for document in sys.argv[1:]:
        for page, passage in draw(document):
            print(f"=== {document} p{page}\n{' '.join(passage.split())}")
