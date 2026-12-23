"""Filled PDF forms: a stored value is either extracted or reported, never silently missing."""

from __future__ import annotations

import io
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, BooleanObject, NameObject, NumberObject, TextStringObject
from reportlab.pdfgen.canvas import Canvas

from tokenless_core import ingest, optimize, to_markdown
from tokenless_core.models import Document

MISSING = "FORM_FIELDS_NOT_EXTRACTED"
Change = Callable[[PdfWriter, dict[str, Any]], None]


def blank_form() -> bytes:
    """The form is on page 2, so that a wrong page reference is noticed."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(600, 800), invariant=True)
    canvas.drawString(50, 700, "Instructions")
    canvas.showPage()
    form = canvas.acroForm
    for y, label in ((700, "Total income"), (660, "Address"), (560, "State"), (520, "Married")):
        canvas.drawString(50, y, label)
    form.textfield(name="income", x=200, y=690, width=100, height=20)
    form.textfield(name="address", x=200, y=590, width=150, height=60, fieldFlags="multiline")
    states = [("New York", "NY"), ("California", "CA")]
    form.choice(name="state", value="NY", options=states, x=200, y=550, width=100, height=20)
    form.checkbox(name="married", x=200, y=510, size=16)
    canvas.save()
    return buffer.getvalue()


def edit(change: Change) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(blank_form())))
    annotations = [item.get_object() for item in writer.pages[1]["/Annots"]]  # type: ignore[attr-defined]
    change(writer, {str(item["/T"]): item for item in annotations})
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def fill(values: dict[str, str]) -> bytes:
    """Fill the form as a PDF tool does, including the drawn appearance of each value."""

    def change(writer: PdfWriter, _: dict[str, Any]) -> None:
        writer.update_page_form_field_values(writer.pages[1], values, auto_regenerate=False)

    return edit(change)


def read(tmp_path: Path, data: bytes) -> Document:
    path = tmp_path / "form.pdf"
    path.write_bytes(data)
    document = ingest(path)
    assert path.read_bytes() == data, "the original is never changed"
    assert not any(page.fell_back for page in optimize(document).pages)
    assert document.pages[0].raw_text == "Instructions"
    assert document.pages[0].warnings == ()
    return document


def test_blank_form_has_no_warning(tmp_path: Path) -> None:
    page = read(tmp_path, blank_form()).pages[1]
    assert "Total income" in page.raw_text
    assert page.warnings == ()


def test_filled_text_and_choice_fields_are_extracted(tmp_path: Path) -> None:
    values = {
        "income": "-48,250.75",
        "address": "12 High Street\nSpringfield",
        "state": "California",  # the label; the form stores the code CA
    }
    document = read(tmp_path, fill(values))
    markdown = to_markdown(optimize(document)).split("<!-- p2 -->")[1]
    for text in ("-48,250.75", "12 High Street", "Springfield", "California"):
        assert text in markdown
    assert document.pages[1].warnings == ()


def store(name: str, value: str, *, appearance: bool) -> Change:
    def change(_: PdfWriter, fields: dict[str, Any]) -> None:
        fields[name][NameObject("/V")] = TextStringObject(value)
        if not appearance:
            del fields[name]["/AP"]

    return change


def test_stored_value_without_appearance_is_extracted(tmp_path: Path) -> None:
    page = read(tmp_path, edit(store("income", "48250", appearance=False))).pages[1]
    assert "48250" in page.raw_text
    assert page.warnings == ()


def test_need_appearances_flag_redraws_old_appearances(tmp_path: Path) -> None:
    def change(writer: PdfWriter, fields: dict[str, Any]) -> None:
        store("income", "48250", appearance=True)(writer, fields)
        form: Any = writer.root_object["/AcroForm"]
        form[NameObject("/NeedAppearances")] = BooleanObject(True)

    page = read(tmp_path, edit(change)).pages[1]
    assert "48250" in page.raw_text
    assert page.warnings == ()


def test_value_that_differs_from_its_appearance_is_reported(tmp_path: Path) -> None:
    """The page shows an empty field, but the file stores a value."""
    page = read(tmp_path, edit(store("income", "48250", appearance=True))).pages[1]
    assert "48250" not in page.raw_text
    assert page.warnings == (MISSING,)


def test_formatted_value_is_not_reported_as_missing(tmp_path: Path) -> None:
    def change(writer: PdfWriter, fields: dict[str, Any]) -> None:
        values = {"income": "48,250.00"}
        writer.update_page_form_field_values(writer.pages[1], values, auto_regenerate=False)
        fields["income"][NameObject("/V")] = TextStringObject("48250")

    page = read(tmp_path, edit(change)).pages[1]
    assert "48,250.00" in page.raw_text
    assert page.warnings == ()


def test_checked_box_is_extracted_or_reported(tmp_path: Path) -> None:
    """A tick drawn as a shape has no text. Losing it silently could reverse an answer."""
    page = read(tmp_path, fill({"married": "/Yes"})).pages[1]
    after_label = page.raw_text.split("Married")[1].strip()
    assert after_label or page.warnings == (MISSING,)


@pytest.mark.parametrize("flag", [2, 32], ids=["hidden", "no-view"])
def test_field_that_the_page_does_not_show_is_ignored(tmp_path: Path, flag: int) -> None:
    def change(writer: PdfWriter, fields: dict[str, Any]) -> None:
        store("income", "48250", appearance=True)(writer, fields)
        fields["income"][NameObject("/F")] = NumberObject(flag)

    page = read(tmp_path, edit(change)).pages[1]
    assert "48250" not in page.raw_text
    assert page.warnings == ()


def test_damaged_field_list_does_not_stop_extraction(tmp_path: Path) -> None:
    def change(writer: PdfWriter, _: dict[str, Any]) -> None:
        form: Any = writer.root_object["/AcroForm"]
        form[NameObject("/Fields")] = ArrayObject([NumberObject(7)])

    assert "Total income" in read(tmp_path, edit(change)).pages[1].raw_text
