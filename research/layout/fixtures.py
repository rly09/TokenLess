"""Generate the layout fixtures: `python -m layout.fixtures` (from research/).

Every document is synthetic. What a perfect result contains is recorded while drawing: paragraphs
in reading order, notes with the words that refer to them, and captions with their targets.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from reportlab.pdfbase.pdfmetrics import stringWidth

from phase0.builder import BODY, BOLD, Builder, wrap
from phase0.prose import Prose

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "layout"
_SIZE = 9.0
_LEADING = 11.0


class _Layout:
    """Places text in columns and records it. `~7` after a word is a raised reference to note 7."""

    def __init__(self, size: tuple[float, float] = (612, 792)) -> None:
        self.doc = Builder(size)
        self.pages: list[dict[str, list[Any]]] = []
        self._start_page()

    def _start_page(self) -> None:
        self.pages.append({"text": [], "footnotes": [], "captions": []})

    @property
    def page(self) -> dict[str, list[Any]]:
        return self.pages[-1]

    def next_page(self) -> None:
        self.doc.next_page()
        self._start_page()

    def line(self, x: float, top: float, value: str, size: float = _SIZE) -> None:
        for index, part in enumerate(value.split("~")):
            text = part
            if index:
                marker = part[: len(part) - len(part.lstrip("0123456789"))]
                self.doc.text(x, top - 0.36 * size, marker, BODY, 0.65 * size)
                x += stringWidth(marker, BODY, 0.65 * size)
                text = part[len(marker) :]
            self.doc.text(x, top, text, BODY, size)
            x += stringWidth(text, BODY, size)

    def heading(self, x: float, top: float, value: str, size: float = 12) -> float:
        self.doc.text(x, top, value, BOLD, size)
        self.page["text"].append(value)
        return top + size * 1.6

    def flow(
        self,
        paragraphs: Sequence[str],
        columns: Sequence[float],
        top: float,
        limit: float,
        width: float,
        size: float = _SIZE,
    ) -> None:
        """Set paragraphs through columns of equal height, breaking them where a column ends."""
        lines: list[tuple[str, float]] = []
        for paragraph in paragraphs:
            wrapped = wrap(paragraph, width, BODY, size)
            lines += [(line, size * 1.22) for line in wrapped[:-1]] + [(wrapped[-1], size * 1.82)]
            self.page["text"].append(paragraph.replace("~", ""))
        height = sum(space for _, space in lines) / len(columns)
        number, y = 0, top
        for line, space in lines:
            if y > top + height and number + 1 < len(columns):
                number, y = number + 1, top
            if y > limit:
                raise ValueError(f"the text needs more room: {y:.0f} of {limit:.0f}")
            self.line(columns[number], y, line, size)
            y += space

    def note(self, x: float, top: float, width: float, marker: str, value: str, word: str) -> float:
        self.doc.canvas.setLineWidth(0.4)
        if not self.page["footnotes"] or self.page["footnotes"][-1]["x"] != x:
            y = self.doc.height - (top - 11)
            self.doc.canvas.line(x, y, x + 60, y)
        for line in wrap(f"~{marker}{value}", width, BODY, 7):
            self.line(x, top, line, 7)
            top += 8.5
        self.page["footnotes"].append({"marker": marker, "text": value, "reference": word, "x": x})
        return top + 1

    def caption(
        self,
        x: float,
        top: float,
        width: float,
        label: str,
        value: str,
        *,
        box: tuple[float, float, float, float] | None = None,
        cell: str | None = None,
    ) -> float:
        for line in wrap(f"{label} {value}", width, BODY, 8):
            self.doc.text(x, top, line, BODY, 8)
            top += 9.8
        self.page["captions"].append(
            {"label": label.rstrip(".:"), "text": f"{label} {value}", "box": box, "cell": cell}
        )
        return top

    def chart(self, x0: float, y0: float, x1: float, y1: float, labels: Sequence[str]) -> None:
        """A curve in a frame with a few labels, given in distances from the top of the page."""
        canvas, height = self.doc.canvas, self.doc.height
        canvas.setLineWidth(0.6)
        canvas.rect(x0, height - y1, x1 - x0, y1 - y0)
        path = canvas.beginPath()
        path.moveTo(x0 + 8, height - y1 + 10)
        path.curveTo(x0 + 40, height - y0 - 5, x1 - 60, height - y1 + 20, x1 - 8, height - y0 - 12)
        canvas.drawPath(path)
        for index, label in enumerate(labels):
            self.doc.text(x0 + 14 + 34 * index, y1 - 6, label, BODY, 7)

    def table(
        self, x: float, top: float, widths: list[float], rows: list[list[str]], *, ruled: bool
    ) -> float:
        return self.doc.table(x, top, widths, rows, ruled=ruled)

    def save(self, path: Path) -> list[dict[str, Any]]:
        self.doc.save(path)
        for page in self.pages:
            for note in page["footnotes"]:
                del note["x"]
        return [{"page": number, **page} for number, page in enumerate(self.pages, 1)]


def _with_reference(text: str, word: str, marker: str) -> str:
    """Put a reference after the sentence `word`, which is added to the paragraph."""
    return f"{text} {word}~{marker} This closes the argument."


_TWO, _TWO_WIDTH = (45.0, 315.0), 250.0
_THREE, _THREE_WIDTH = (45.0, 222.0, 399.0), 166.0


def three_column_paper(path: Path) -> list[dict[str, Any]]:
    """Three columns below a wide title and abstract; notes; a wide table that ends the columns."""
    layout, prose = _Layout(), Prose(31)
    layout.heading(130, 60, "Layout Reconstruction in Synthetic Archives", 17)
    layout.flow(["Abstract. " + prose.paragraph(5)], [90], 90, 160, 432)
    text = [prose.paragraph(5) for _ in range(9)]
    text[1] = _with_reference(text[1], "The first batch was discarded.", "1")
    text[7] = _with_reference(text[7], "Later batches were kept.", "2")
    layout.flow(text, _THREE, 175, 700, _THREE_WIDTH)
    first = "Batches without a serial number were not examined at all."
    layout.note(45, 726, _THREE_WIDTH, "1", first, "batch was discarded.")
    second = "Storage conditions are described in the archive manual."
    layout.note(399, 726, _THREE_WIDTH, "2", second, "batches were kept.")
    layout.next_page()
    layout.flow([prose.paragraph(5) for _ in range(4)], _THREE, 60, 290, _THREE_WIDTH)
    rows = [
        ["Site", "Samples", "Loss"],
        ["Station North", "412", "1.8%"],
        ["Station South", "377", "2.4%"],
        ["Station East", "298", "0.9%"],
    ]
    title = "Samples per site and share of lost records."
    layout.caption(45, 312, 520, "Table 1.", title, cell="Station South")
    layout.table(45, 335, [240, 140, 140], rows, ruled=True)
    layout.flow([prose.paragraph(5) for _ in range(6)], _THREE, 430, 740, _THREE_WIDTH)
    return layout.save(path)


def mixed_columns(path: Path) -> list[dict[str, Any]]:
    """One page with one, two and three columns; one with a wide figure across two columns."""
    layout, prose = _Layout(), Prose(32)
    layout.heading(45, 60, "1 Overview of the Collection", 13)
    layout.flow([prose.paragraph(5)], [45], 82, 140, 520)
    layout.flow([prose.paragraph(5) for _ in range(4)], _TWO, 160, 370, _TWO_WIDTH)
    layout.heading(45, 400, "2 A Heading Across All Columns of This Page", 13)
    layout.flow([prose.paragraph(5) for _ in range(6)], _THREE, 430, 740, _THREE_WIDTH)
    layout.next_page()
    layout.flow([prose.paragraph(5) for _ in range(5)], _TWO, 60, 315, _TWO_WIDTH)
    layout.chart(100, 330, 510, 480, ["low", "medium", "high"])
    title = "Response of the array over one complete cycle, measured twice."
    layout.caption(100, 496, 410, "Figure 1:", title, box=(100, 330, 510, 480))
    layout.flow([prose.paragraph(5) for _ in range(4)], _TWO, 540, 760, _TWO_WIDTH)
    return layout.save(path)


def several_figures(path: Path) -> list[dict[str, Any]]:
    """Two figures side by side, one below, and sentences that begin with a figure label."""
    layout, prose = _Layout(), Prose(33)
    layout.chart(45, 60, 285, 190, ["a", "b"])
    layout.chart(325, 60, 565, 190, ["c", "d"])
    title = "Drift of the first sensor. The dashed line is the limit."
    layout.caption(45, 206, 240, "Fig. 1.", title, box=(45, 60, 285, 190))
    title = "Drift of the second sensor after it was calibrated."
    layout.caption(325, 206, 240, "Fig. 2.", title, box=(325, 60, 565, 190))
    sentence = "Figure 2 shows the opposite trend. " + prose.paragraph(5)
    text = [prose.paragraph(5), sentence, *(prose.paragraph(4) for _ in range(3))]
    layout.flow(text, _TWO, 235, 490, _TWO_WIDTH)
    layout.chart(120, 510, 490, 660, ["one", "two", "three"])
    title = "Both sensors on one scale."
    layout.caption(120, 676, 370, "Fig. 3.", title, box=(120, 510, 490, 660))
    return layout.save(path)


def captioned_tables(path: Path) -> list[dict[str, Any]]:
    """Table captions above and below, ruled and unruled, and a sentence with a table label."""
    layout, prose = _Layout(), Prose(34)
    layout.flow([prose.paragraph(5)], [60], 60, 125, 490)
    rows = [["Region", "Q1", "Q2"], ["Coast", "118.4", "121.9"], ["Inland", "96.2", "88.7"]]
    layout.caption(60, 135, 400, "Table 1:", "Revenue by region in millions.", cell="Inland")
    layout.table(60, 158, [200, 100, 100], rows, ruled=True)
    sentence = "Table 1 excludes the islands. " + prose.paragraph(5)
    layout.flow([sentence], [60], 240, 310, 490)
    rows = [["Year", "Staff", "Sites"], ["2021", "412", "9"], ["2022", "455", "11"]]
    layout.table(60, 330, [200, 100, 100], [*rows, ["2023", "467", "12"]], ruled=False)
    title = "Staff and sites at the end of each year."
    layout.caption(60, 404, 400, "Table 2:", title, cell="455")
    layout.flow([prose.paragraph(5) for _ in range(3)], [60], 440, 740, 490)
    return layout.save(path)


def rotated_columns(path: Path) -> list[dict[str, Any]]:
    """Pages turned by 90 and 270 degrees with three columns and a note."""
    layout, prose = _Layout(), Prose(35)
    for number, angle in enumerate((90, 270), 1):
        if number > 1:
            layout.next_page()
        # ReportLab swaps the media box of rotated pages, so draw inside the swapped width.
        layout.doc.canvas.setPageRotation(angle)
        layout.doc.height = 612
        text = [prose.paragraph(5) for _ in range(9)]
        text[1] = _with_reference(text[1], "The rotation was intended.", str(number))
        layout.flow(text, (45, 290, 535), 60, 530, 220)
        note = "Wide pages were bound sideways in the volume."
        layout.note(45, 562, 220, str(number), note, "rotation was intended.")
    return layout.save(path)


def uncertain_columns(path: Path) -> list[dict[str, Any]]:
    """Pages that must not be read as columns: a table of text cells, and lines of a dialogue."""
    layout, prose = _Layout(), Prose(36)
    top = 70.0
    for _ in range(9):
        # A label of two lines beside a text of three: each pair belongs together.
        label = wrap(prose.paragraph(2), 150, BODY, _SIZE)[:2]
        cell = wrap(prose.paragraph(4), 330, BODY, _SIZE)[:3]
        for x, lines in ((45.0, label), (225.0, cell)):
            for index, line in enumerate(lines):
                layout.line(x, top + index * _LEADING, line)
        layout.page["text"] += [" ".join(label), " ".join(cell)]
        top += 3 * _LEADING + 14
    layout.next_page()
    top = 70.0
    for _ in range(12):
        # Lines of uneven length leave a ragged white strip that some of them cross.
        for line in wrap(prose.paragraph(3), 500, BODY, _SIZE):
            left, _, right = line.partition(", ")
            layout.line(45, top, left)
            if right:
                layout.line(60 + stringWidth(left, BODY, _SIZE), top, right)
            layout.page["text"] += [part for part in (left, right) if part]
            top += _LEADING
        top += 8
    return layout.save(path)


def column_beside_float(path: Path) -> list[dict[str, Any]]:
    """Three columns with figures and tables over two of them. The other column runs on."""
    layout, prose = _Layout(), Prose(37)
    first, second, third = _THREE
    right = second + _THREE_WIDTH
    for column in (first, second):
        layout.flow([prose.paragraph(4) for _ in range(3)], [column], 60, 520, _THREE_WIDTH)
    layout.flow([prose.paragraph(4) for _ in range(4)], [third], 60, 760, _THREE_WIDTH)
    layout.chart(first, 530, right, 650, ["low", "medium", "high"])
    title = "Output of both stages over one year. " + prose.paragraph(3)
    layout.caption(first, 666, right - first, "Figure 1:", title, box=(first, 530, right, 650))
    layout.next_page()
    rows = [["Site", "2021", "2022"], ["Harbour", "31.4", "35.9"], ["Hill", "12.7", "11.8"]]
    layout.caption(first, 60, right - first, "Table 1:", "Output by site and year.", cell="Hill")
    layout.table(first, 80, [160, 90, 90], rows, ruled=True)
    layout.flow([prose.paragraph(4) for _ in range(4)], [first], 160, 760, _THREE_WIDTH)
    layout.flow([prose.paragraph(4) for _ in range(3)], [second], 160, 620, _THREE_WIDTH)
    layout.flow([prose.paragraph(4) for _ in range(4)], [third], 60, 640, _THREE_WIDTH)
    rows = [["Site", "Staff", "Area"], ["Harbour", "41", "3.6"], ["Hill", "17", "9.2"]]
    layout.caption(second, 655, right - first, "Table 2:", "Staff and area by site.", cell="9.2")
    layout.table(second, 675, [160, 90, 90], rows, ruled=True)
    return layout.save(path)


def small_indents(path: Path) -> list[dict[str, Any]]:
    """Paragraphs marked only by an indent below one em, a heading close above, and references."""
    layout, prose = _Layout(), Prose(38)
    for number, x in enumerate(_TWO):
        top = 60.0
        for index in range(5):
            text, indent = prose.paragraph(4), 0.9 * _SIZE
            if index == 0:  # the first paragraph below a heading is not indented
                title = ("Methods", "Results")[number]
                layout.heading(x, top, title, 1.1 * _SIZE)
                top, indent = top + 13, 0.0
            first = wrap(text, _TWO_WIDTH - indent, BODY, _SIZE)[0]
            layout.line(x + indent, top, first)
            for line in wrap(text.removeprefix(first).strip(), _TWO_WIDTH, BODY, _SIZE):
                top += _LEADING
                layout.line(x, top, line)
            top += _LEADING
            layout.page["text"].append(text)
    top = 640.0
    entries = []
    for _ in range(4):
        entry = wrap(prose.paragraph(1) + " " + prose.paragraph(1), 240, BODY, 8)
        for index, line in enumerate(entry):
            layout.line(_TWO[1] + (7.2 if index else 0), top, line, 8)
            top += 9.6
        entries.append(" ".join(entry))
    layout.page["text"].append(" ".join(entries))
    return layout.save(path)


FIXTURES: dict[str, Callable[[Path], list[dict[str, Any]]]] = {
    "three_column_paper": three_column_paper,
    "mixed_columns": mixed_columns,
    "column_beside_float": column_beside_float,
    "small_indents": small_indents,
    "several_figures": several_figures,
    "captioned_tables": captioned_tables,
    "rotated_columns": rotated_columns,
    "uncertain_columns": uncertain_columns,
}


def generate(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, object]] = {}
    for name, build in FIXTURES.items():
        path = directory / f"{name}.pdf"
        pages = build(path)
        path.with_suffix(".truth.json").write_text(
            json.dumps({"fixture": name, "pages": pages}, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        manifest[name] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "pages": len(pages),
            "description": (build.__doc__ or "").strip(),
            "source": "generated by research/layout/fixtures.py; synthetic text",
            "language": "en",
        }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")


if __name__ == "__main__":
    generate(FIXTURE_DIR)
    print(f"Wrote {len(FIXTURES)} fixtures to {FIXTURE_DIR}")
