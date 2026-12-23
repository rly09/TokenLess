"""Generate the Phase 0 fixture corpus: `python -m phase0.fixtures` (from research/)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

from phase0.builder import MONO, Builder
from phase0.prose import Prose

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "phase0"
SCAN_DPI = 110


def research_two_column(path: Path) -> list[dict[str, object]]:
    """Two-column paper: running head, page numbers, footnotes, citations, hyphenation."""
    doc, prose = Builder(), Prose(11)
    left, right, width = 54.0, 318.0, 240.0
    titles = ["Introduction", "Related Work", "Method", "Experiments", "Discussion"]
    for number, title in enumerate(titles, start=1):
        if number > 1:
            doc.next_page()
        doc.furniture(54, 36, "Preprint - Journal of Synthetic Measurement, Vol. 7")
        doc.furniture(300, 762, str(number))
        top = 80.0
        if number == 1:
            top = doc.heading(120, 80, "Conservative Extraction of Synthetic Records", 17)
            abstract = "Abstract. " + prose.paragraph(5)
            top = doc.paragraph(90, top, 432, abstract, size=9) + 6
        start = doc.heading(left, top, f"{number}. {title}", 12)
        for x, y in ((left, start), (right, top)):
            while y < 610:
                cite = f" See [{number}, {number + 12}] for non-linear cases."
                y = doc.paragraph(x, y, width, prose.paragraph(4) + cite)
            if x == left:
                note = f"{number} Values exclude the {number * 3} trials that did not converge."
                doc.paragraph(x, 706, width, note, size=8)
                doc.truth.facts.append(f"exclude the {number * 3} trials that did not converge")
        doc.truth.facts.append(f"See [{number}, {number + 12}] for non-linear cases.")
    return doc.save(path)


def interleaved_columns(path: Path) -> list[dict[str, object]]:
    """Two columns whose content stream alternates between columns on every row."""
    from phase0.builder import wrap

    doc, prose = Builder(), Prose(12)
    for number in (1, 2):
        if number > 1:
            doc.next_page()
        columns = [[prose.paragraph(5) for _ in range(4)] for _ in range(2)]
        lines = [[wrap(text, 240, "Times-Roman", 10) for text in column] for column in columns]
        flat = [[line for text in column for line in [*text, ""]] for column in lines]
        for row in range(max(map(len, flat))):
            for x, column in zip((54, 318), flat, strict=True):
                if row < len(column) and column[row]:
                    doc.text(x, 90 + row * 12, column[row])
        for column in columns:
            doc.truth.body.extend(column)
    return doc.save(path)


def lecture_notes(path: Path) -> list[dict[str, object]]:
    """Landscape slides with heavy per-slide furniture, bullets and code."""
    doc, prose = Builder((720, 405)), Prose(13)
    topics = [
        "Overview",
        "Sampling",
        "Bias",
        "Variance",
        "Estimators",
        "Limits",
        "Worked example",
        "Common mistakes",
        "Exercises",
        "Summary",
    ]
    for number, topic in enumerate(topics, start=1):
        if number > 1:
            doc.next_page()
        doc.furniture(40, 24, "STAT 210 - Introduction to Measurement")
        doc.furniture(40, 392, "Department of Applied Statistics | Spring 2024")
        doc.furniture(640, 392, f"{number} / {len(topics)}")
        top = doc.heading(40, 80, topic, 22)
        for _ in range(4):
            top = doc.paragraph(56, top, 580, prose.sentence(), size=14, prefix="\u2022 ")
        if topic == "Worked example":
            code = [
                "def mean(values):",
                "    total = sum(values)",
                "    return total / len(values)",
            ]
            for line in code:
                doc.text(56, top, line, MONO, 12)
                top += 14
            doc.truth.body.extend(line.strip() for line in code)
            doc.truth.facts.append("    return total / len(values)")
    return doc.save(path)


def financial_tables(path: Path) -> list[dict[str, object]]:
    """Ruled and unruled tables with negatives, units, percentages and an empty cell."""
    doc, prose = Builder(), Prose(14)
    for number in range(1, 5):
        if number > 1:
            doc.next_page()
        doc.furniture(54, 36, "Example Holdings - Annual Report 2023")
        doc.furniture(300, 762, f"Page {number} of 4")
        top = doc.heading(54, 84, f"Segment {number}")
        top = doc.paragraph(54, top, 500, prose.paragraph(3)) + 12
        rows = [["USD thousands", "2021", "2022", "2023"]]
        for label in ("Revenue", "Cost of sales", "Impairment", "Net result"):
            values = [f"{number * 1000 + len(label) * 37 + year * 211:,}" for year in range(3)]
            if label in ("Impairment", "Net result"):
                values[1] = f"({values[1]})"
            if label == "Impairment":
                values[0] = ""
            rows.append([label, *values])
        top = doc.table(54, top, [170, 90, 90, 90], rows, ruled=True) + 14
        ratio = [["Ratio", "2022", "2023"]]
        ratio += [
            ["Gross margin", f"{number}1.4%", f"-{number}.2%"],
            ["Debt / equity", f"0.{number}7", f"1.{number}3"],
            ["Coverage", f"{number}.5x", "n/a"],
        ]
        top = doc.table(54, top, [170, 90, 90], ratio, ruled=False) + 10
        note = (
            f"Amounts are unaudited and must not be compared with periods before {2010 + number}."
        )
        doc.paragraph(54, top, 500, note)
        doc.truth.facts += [note, f"-{number}.2%", rows[4][2]]
    return doc.save(path)


def equations(path: Path) -> list[dict[str, object]]:
    """Greek letters, operators, superscripts, subscripts and numbered equations."""
    doc, prose = Builder(), Prose(15)
    samples: list[tuple[list[tuple[str, int]], str]] = [
        ([("E = mc", 0), ("2", 1)], "E = mc^2"),
        ([("\u03c3", 0), ("2", 1), (" \u2265 10", 0), ("-3", 1)], "\u03c3^2 \u2265 10^{-3}"),
        (
            [("x", 0), ("ij", -1), (" \u2208 A \u2227 y", 0), ("k", -1), (" \u2260 0", 0)],
            "x_{ij} \u2208 A \u2227 y_k \u2260 0",
        ),
        (
            [("\u2211 \u03b1", 0), ("i", -1), (" \u2264 \u222b f(t) dt", 0)],
            "\u2211 \u03b1_i \u2264 \u222b f(t) dt",
        ),
    ]
    for page in range(1, 4):
        if page > 1:
            doc.next_page()
        top = doc.heading(72, 84, f"Section {page}")
        for index, (parts, expected) in enumerate(samples):
            top = doc.paragraph(72, top, 460, prose.paragraph(3)) + 8
            doc.runs(200, top, parts)
            label = f"({page}.{index + 1})"
            doc.right(532, top, label, "TokenlessMath", 11)
            doc.truth.body.append("".join(part for part, _ in parts) + f" {label}")
            doc.truth.facts.append(expected)
            top += 26
    return doc.save(path)


def clean_report(path: Path) -> list[dict[str, object]]:
    """Control document with no furniture. Large savings here would indicate content loss."""
    doc, prose = Builder(), Prose(16)
    for page in range(1, 4):
        if page > 1:
            doc.next_page()
        top = doc.heading(72, 90, f"Findings, part {page}")
        for _ in range(7):
            top = doc.paragraph(72, top, 468, prose.paragraph(5))
    return doc.save(path)


def adversarial_repeats(path: Path) -> list[dict[str, object]]:
    """Repeated text that looks like furniture but carries meaning. None of it may be removed."""
    doc, prose = Builder(), Prose(17)
    header = ["Reagent", "Lot", "Dose (mg)"]
    for page in range(1, 6):
        if page > 1:
            doc.next_page()
        # A continued unruled table: its column header recurs in the margin band on every page.
        rows = [header]
        rows += [
            [f"Compound {page}{row}", f"L{page * row + 40}", f"{page * row * 0.5:.1f}"]
            for row in range(1, 9)
        ]
        top = doc.table(72, 60, [180, 100, 100], rows, ruled=False) + 20
        warning = "WARNING: Do not administer with anticoagulants."
        top = doc.paragraph(72, top, 460, warning)
        for _ in range(5):
            top = doc.paragraph(72, top, 460, prose.paragraph(4))
        # A total that differs only in digits but does not follow the page number.
        total = f"Subtotal {page * page * 137}"
        doc.text(72, 750, total)
        doc.truth.body.append(total)
        doc.truth.facts += [warning, total, " ".join(header)]
    return doc.save(path)


def mixed_scanned(path: Path) -> list[dict[str, object]]:
    """Text page, then an image-only page, then a rotated text page."""
    doc, prose = Builder(), Prose(18)
    top = 90.0
    for _ in range(4):
        top = doc.paragraph(72, top, 460, prose.paragraph(4))
    scan = Builder()
    y = 90.0
    for _ in range(4):
        y = scan.paragraph(72, y, 460, prose.paragraph(4))
    temporary = path.with_suffix(".scan.tmp")
    scan.save(temporary)
    import pymupdf  # only to regenerate fixtures: requirements-comparison.lock

    with pymupdf.open(temporary, filetype="pdf") as rendered:
        png = rendered[0].get_pixmap(dpi=SCAN_DPI, colorspace=pymupdf.csGRAY).tobytes("png")
    temporary.unlink()
    doc.next_page()
    doc.image(png, 0, 0, 612, 792)
    doc.truth.image_only = True
    doc.next_page()
    # ReportLab swaps the media box of rotated pages, so draw inside the swapped width.
    doc.canvas.setPageRotation(90)
    doc.height = 612
    top = 90
    for _ in range(4):
        top = doc.paragraph(72, top, 600, prose.paragraph(4))
    return doc.save(path)


FIXTURES: dict[str, Callable[[Path], list[dict[str, object]]]] = {
    "research_two_column": research_two_column,
    "interleaved_columns": interleaved_columns,
    "lecture_notes": lecture_notes,
    "financial_tables": financial_tables,
    "equations": equations,
    "clean_report": clean_report,
    "adversarial_repeats": adversarial_repeats,
    "mixed_scanned": mixed_scanned,
}


def generate(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, object]] = {}
    for name, build in FIXTURES.items():
        path = directory / f"{name}.pdf"
        pages = build(path)
        truth = {"fixture": name, "pages": pages}
        path.with_suffix(".truth.json").write_text(
            json.dumps(truth, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        manifest[name] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "pages": len(pages),
            "description": (build.__doc__ or "").strip(),
            "source": "generated by research/phase0/fixtures.py; synthetic text",
            "language": "en",
        }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")


if __name__ == "__main__":
    generate(FIXTURE_DIR)
    print(f"Wrote {len(FIXTURES)} fixtures to {FIXTURE_DIR}")
