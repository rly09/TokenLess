"""Draws fixture PDFs line by line and records what a perfect extraction would contain."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

BODY, BOLD, MONO, MATH = "Times-Roman", "Times-Bold", "Courier", "TokenlessMath"
_SPLITS = {
    "configuration": 6,
    "documentation": 8,
    "representation": 9,
    "transformation": 9,
    "measurement": 7,
    "evaluation": 5,
    "calibration": 5,
    "independent": 5,
    "temperature": 7,
    "observations": 6,
    "consistently": 7,
    "recalibrated": 7,
    "participating": 7,
}


@dataclass
class PageTruth:
    """Body units in reading order. Furniture is expected to be removable, traps are not."""

    body: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    table_rows: list[list[str]] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)
    furniture: list[str] = field(default_factory=list)
    image_only: bool = False


class Builder:
    def __init__(self, size: tuple[float, float] = (612, 792)) -> None:
        self.width, self.height = size
        self._buffer = io.BytesIO()
        self.canvas = canvas.Canvas(self._buffer, pagesize=size, invariant=1)
        self.pages: list[PageTruth] = [PageTruth()]
        if MATH not in pdfmetrics.getRegisteredFontNames():
            import pymupdf  # only to regenerate fixtures: requirements-comparison.lock

            # Droid Sans Fallback (Apache-2.0) ships inside PyMuPDF; only used glyphs are embedded.
            pdfmetrics.registerFont(TTFont(MATH, io.BytesIO(pymupdf.Font("cjk").buffer)))

    @property
    def truth(self) -> PageTruth:
        return self.pages[-1]

    def next_page(self) -> None:
        self.canvas.showPage()
        self.pages.append(PageTruth())

    def text(self, x: float, top: float, value: str, font: str = BODY, size: float = 10) -> None:
        """Draw at a distance from the top of the page."""
        self.canvas.setFont(font, size)
        self.canvas.drawString(x, self.height - top, value)

    def right(self, x: float, top: float, value: str, font: str = BODY, size: float = 10) -> None:
        self.canvas.setFont(font, size)
        self.canvas.drawRightString(x, self.height - top, value)

    def furniture(self, x: float, top: float, value: str, size: float = 8) -> None:
        self.text(x, top, value, size=size)
        self.truth.furniture.append(value)

    def heading(self, x: float, top: float, value: str, size: float = 14) -> float:
        self.text(x, top, value, BOLD, size)
        self.truth.headings.append(value)
        self.truth.body.append(value)
        return top + size * 1.6

    def paragraph(
        self,
        x: float,
        top: float,
        width: float,
        value: str,
        *,
        font: str = BODY,
        size: float = 10,
        prefix: str = "",
    ) -> float:
        for line in wrap(prefix + value, width, font, size):
            self.text(x, top, line, font, size)
            top += size * 1.2
        self.truth.body.append(prefix + value)
        return top + size * 0.7

    def runs(self, x: float, top: float, parts: list[tuple[str, int]], size: float = 11) -> None:
        """Draw math-font runs; script is 1 for superscript, -1 for subscript, 0 for normal."""
        text = self.canvas.beginText(x, self.height - top)
        for value, script in parts:
            text.setFont(MATH, size * (0.65 if script else 1))
            text.setRise(size * 0.35 * script if script > 0 else size * 0.2 * script)
            text.textOut(value)
        self.canvas.drawText(text)

    def table(
        self, x: float, top: float, widths: list[float], rows: list[list[str]], *, ruled: bool
    ) -> float:
        height = 16.0
        for index, row in enumerate(rows):
            left = x
            baseline = top + index * height
            for column, (cell, width) in enumerate(zip(row, widths, strict=True)):
                font = BOLD if index == 0 else BODY
                if column == 0:
                    self.text(left + 4, baseline, cell, font, 9)
                else:
                    self.right(left + width - 4, baseline, cell, font, 9)
                left += width
            self.truth.table_rows.append(row)
            self.truth.body.append(" ".join(cell for cell in row if cell))
        if ruled:
            edges = [x + sum(widths[:index]) for index in range(len(widths) + 1)]
            levels = [self.height - (top - 11 + index * height) for index in range(len(rows) + 1)]
            self.canvas.setLineWidth(0.5)
            self.canvas.grid(edges, levels)
        return top + len(rows) * height + 8

    def image(self, png: bytes, x: float, top: float, width: float, height: float) -> None:
        from reportlab.lib.utils import ImageReader

        reader = ImageReader(io.BytesIO(png))
        self.canvas.drawImage(reader, x, self.height - top - height, width, height)

    def save(self, path: Path) -> list[dict[str, Any]]:
        self.canvas.showPage()
        self.canvas.save()
        path.write_bytes(self._buffer.getvalue())
        return [{"page": index + 1, **vars(page)} for index, page in enumerate(self.pages)]


def wrap(value: str, width: float, font: str, size: float) -> list[str]:
    """Greedy line breaking with hyphenation, as a typesetter would produce."""
    lines: list[str] = []
    current = ""
    for word in value.split(" "):
        candidate = f"{current} {word}" if current else word
        if pdfmetrics.stringWidth(candidate, font, size) <= width:
            current = candidate
            continue
        head, tail = _hyphenate(word, current, width, font, size)
        lines.append(f"{current} {head}" if head else current)
        current = tail
    return [*lines, current]


def _hyphenate(word: str, current: str, width: float, font: str, size: float) -> tuple[str, str]:
    if "-" in word.strip("-"):
        split = word.index("-") + 1
        head, tail = word[:split], word[split:]
    else:
        core = word.strip(".,;:()").lower()
        if core not in _SPLITS or not word.lower().startswith(core):
            return "", word
        split = _SPLITS[core]
        head, tail = word[:split] + "-", word[split:]
    fits = pdfmetrics.stringWidth(f"{current} {head}", font, size) <= width
    return (head, tail) if fits else ("", word)
