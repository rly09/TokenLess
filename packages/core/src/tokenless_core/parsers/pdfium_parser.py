"""pypdfium2 adapter. The only module allowed to import `pypdfium2` (ADR-008).

It runs in the calling process. Untrusted files must go through `IsolatedParser` (ADR-013).
PDFium is not thread-safe: do not run this parser from several threads at once.
"""

from __future__ import annotations

import ctypes
import math
import re
import time
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from importlib.metadata import version
from itertools import pairwise
from math import hypot
from typing import Any, NamedTuple

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from tokenless_core.config import Limits
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.intake import SourceFile
from tokenless_core.models import BBox, Document, Page
from tokenless_core.parsers._drawings import MAX_DRAWINGS, group_drawings
from tokenless_core.parsers._glyph_names import GlyphNames
from tokenless_core.parsers._pdfium_layout import (
    Glyph,
    Rule,
    Style,
    build_blocks,
    build_lines,
    find_tables,
)
from tokenless_core.parsers._tables import place_tables

_STAGE = "extraction"
_FONT_FIXED_PITCH = 1
_FONT_FORCE_BOLD = 1 << 18
# PDFium's font weight is derived from stem width and reports 740 for some regular fonts, so
# the name decides. "CMBX" and "CMTT" are the TeX bold and typewriter fonts.
_BOLD_NAME = re.compile(r"bold|black|heavy|cmbx", re.IGNORECASE)
_MONO_NAME = re.compile(r"courier|mono|consol|menlo|typewriter|cmtt", re.IGNORECASE)
_MIN_RULE = 20.0  # points: a shorter line separates nothing
_THIN = 3.0  # points: a filled rectangle this thin is a drawn rule
_MAX_FORM_DEPTH = 8
_TEXT_ANNOTATIONS = {raw.FPDF_ANNOT_WIDGET, raw.FPDF_ANNOT_FREETEXT, raw.FPDF_ANNOT_STAMP}
_CHECK_FIELDS = {raw.FPDF_FORMFIELD_CHECKBOX, raw.FPDF_FORMFIELD_RADIOBUTTON}
_CHOICE_FIELDS = {raw.FPDF_FORMFIELD_COMBOBOX, raw.FPDF_FORMFIELD_LISTBOX}
_NOT_SHOWN = raw.FPDF_ANNOT_FLAG_HIDDEN | raw.FPDF_ANNOT_FLAG_NOVIEW
_MIN_UNIQUE_VALUE = 8  # shorter form values can occur elsewhere on the page by chance
_NO_WIDTH = 0.01  # points: PDFium skips text objects narrower than this
_MIN_TEXT_SIZE = 0.5  # points: smaller text is hidden data, such as the source of a formula
_SCAN_COVERAGE = 0.8  # share of the page covered by images
_SPARSE_TEXT = 200  # visible characters; fewer over a full-page image is a stamp or a cover
_MIN_SPACE_SHARE = 0.08  # English prose has about one space per six characters

_Matrix = tuple[float, float, float, float, float, float]
_IDENTITY: _Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
_Object = tuple[Any, _Matrix]  # PDFium object and the matrix of its enclosing forms
_ToPage = Callable[[float, float], tuple[float, float]]


class _Span(NamedTuple):
    """Properties shared by all characters of one PDF text object."""

    order: int  # position of the text object in the page content
    size: float
    direction: tuple[float, float]
    style: Style
    hidden: bool  # invisible text, normally the text layer of a scan


class _Text(NamedTuple):
    glyphs: list[Glyph]
    unmapped: bool
    outside: bool
    has_hidden: bool


class _Field(NamedTuple):
    """What a filled form field stores, to verify that it reached the extracted text."""

    box: tuple[float, float, float, float]  # PDF user space
    value: str | None  # None for a checked box, where any mark is enough


class _Drawings(NamedTuple):
    rules: list[Rule]
    shapes: list[tuple[BBox, bool]]  # box, and whether it is a line or plain box
    has_images: bool
    image_area: float
    has_figures: bool  # drawn shapes other than rules, for example letters drawn as outlines


class PdfiumParser:
    @property
    def parser_id(self) -> str:
        return f"pypdfium2-{version('pypdfium2')}"

    def parse(self, source: SourceFile, limits: Limits) -> Document:
        deadline = time.perf_counter() + limits.max_seconds
        pdf = _open(source.data)
        names = GlyphNames(source.data)
        try:
            count = len(pdf)
            if count > limits.max_pages:
                raise TokenlessError(
                    ErrorCode.PAGE_LIMIT_EXCEEDED,
                    f"The PDF has {count} pages; the limit is {limits.max_pages}.",
                    stage=_STAGE,
                )
            pages: list[Page] = []
            characters = 0
            for index in range(count):
                if time.perf_counter() > deadline:
                    raise TokenlessError(
                        ErrorCode.TIME_LIMIT_EXCEEDED,
                        "Extraction exceeded the configured time limit.",
                        stage=_STAGE,
                        page=index + 1,
                    )
                pages.append(_parse_page(pdf, index, names))
                characters += len(pages[-1].raw_text)
                if characters > limits.max_text_chars:
                    raise TokenlessError(
                        ErrorCode.TEXT_LIMIT_EXCEEDED,
                        f"The PDF has more text than the limit of {limits.max_text_chars} "
                        "characters.",
                        stage=_STAGE,
                        page=index + 1,
                    )
        finally:
            pdf.close()
        return Document(
            content_hash=source.content_hash,
            size_bytes=source.size_bytes,
            parser=self.parser_id,
            pages=tuple(pages),
        )


def _open(data: bytes) -> Any:  # noqa: ANN401 - pypdfium2 is untyped
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        if raw.FPDF_GetLastError() == raw.FPDF_ERR_PASSWORD:
            raise TokenlessError(
                ErrorCode.PDF_ENCRYPTED, "The PDF is password protected.", stage=_STAGE
            ) from error
        raise TokenlessError(
            ErrorCode.PDF_CORRUPT, "The PDF is damaged and could not be opened.", stage=_STAGE
        ) from error
    # Makes PDFium draw stored field values that the file has no appearance for.
    pdf.init_forms()
    if len(pdf) == 0:
        pdf.close()
        raise TokenlessError(ErrorCode.PDF_CORRUPT, "The PDF has no readable pages.", stage=_STAGE)
    return pdf


def _open_page(pdf: Any, index: int) -> tuple[Any, bool, list[_Field]]:  # noqa: ANN401
    """PDFium's text functions skip form fields and text notes, so merge them into the page.

    This changes only the copy in memory. The second result is False if merging failed.
    The third lists what the filled fields store.
    """
    page = pdf[index]
    kinds = set()
    fields: list[_Field] = []
    for position in range(raw.FPDFPage_GetAnnotCount(page)):
        annotation = raw.FPDFPage_GetAnnot(page, position)
        kind = raw.FPDFAnnot_GetSubtype(annotation)
        kinds.add(kind)
        if kind == raw.FPDF_ANNOT_WIDGET and pdf.formenv:
            fields.extend(_stored_field(pdf.formenv, annotation))
        raw.FPDFPage_CloseAnnot(annotation)
    if not kinds & _TEXT_ANNOTATIONS:
        return page, True, fields
    status = raw.FPDFPage_Flatten(page, raw.FLAT_NORMALDISPLAY)
    page.close()
    return pdf[index], status != raw.FLATTEN_FAIL, fields


def _stored_field(form: Any, annotation: Any) -> Iterator[_Field]:  # noqa: ANN401
    if raw.FPDFAnnot_GetFlags(annotation) & _NOT_SHOWN:
        return
    kind = raw.FPDFAnnot_GetFormFieldType(form, annotation)
    values: list[str | None] = []
    if kind in _CHECK_FIELDS:
        if raw.FPDFAnnot_IsChecked(form, annotation):
            values = [None]
    elif kind in _CHOICE_FIELDS:  # the page shows the label, not the stored export value
        values = [
            _wide_string(raw.FPDFAnnot_GetOptionLabel, form, annotation, option)
            for option in range(raw.FPDFAnnot_GetOptionCount(form, annotation))
            if raw.FPDFAnnot_IsOptionSelected(form, annotation, option)
        ]
    elif kind == raw.FPDF_FORMFIELD_TEXTFIELD:
        values = [_wide_string(raw.FPDFAnnot_GetFormFieldValue, form, annotation)]
    box = raw.FS_RECTF()
    raw.FPDFAnnot_GetRect(annotation, box)
    for value in values:
        if value is None or value.strip():
            yield _Field((box.left, box.bottom, box.right, box.top), value)


def _wide_string(function: Callable[..., int], *arguments: Any) -> str:  # noqa: ANN401
    """Call a PDFium function that writes UTF-16 and returns the size in bytes."""
    size = function(*arguments, None, 0)
    buffer = ctypes.create_string_buffer(size + 2)
    function(*arguments, ctypes.cast(buffer, ctypes.POINTER(raw.FPDF_WCHAR)), size)
    return buffer.raw[: max(size - 2, 0)].decode("utf-16-le", "replace")


def _is_extracted(field: _Field, glyphs: list[Glyph], page_text: str, to_page: _ToPage) -> bool:
    box = _box(to_page, *field.box)
    inside = "".join(
        glyph.text
        for glyph in glyphs
        if box.x0 <= (glyph.bbox.x0 + glyph.bbox.x1) / 2 <= box.x1
        and box.y0 <= (glyph.bbox.y0 + glyph.bbox.y1) / 2 <= box.y1
    )
    if field.value is None:
        return bool(inside.strip())
    value = _comparable(field.value)
    return value in _comparable(inside) or (
        len(value) >= _MIN_UNIQUE_VALUE and value in _comparable(page_text)
    )


def _comparable(text: str) -> str:
    """Letters and digits only: a form may show the stored 48250 as "48,250.00"."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(filter(str.isalnum, text)) or "".join(text.split())


def _parse_page(pdf: Any, index: int, names: GlyphNames) -> Page:  # noqa: ANN401
    number = index + 1
    try:
        page, merged, fields = _open_page(pdf, index)
        try:
            objects = list(_objects(page))
            textpage = _load_text(page, objects)
            try:
                rotation = _reading_rotation(objects, page.get_rotation())
                to_page, width, height = _page_transform(page, rotation)
                drawings = _read_drawings(objects, to_page)
                text = _read_glyphs(
                    textpage,
                    _content_order(objects) if rotation or page.get_rotation() else {},
                    to_page,
                    (width, height),
                    lambda font, code: names.lookup(index, font, code),
                    lambda font, char: names.is_guessed_dingbat(index, font, char),
                )
            finally:
                textpage.close()
        finally:
            page.close()
    except pdfium.PdfiumError as error:
        raise TokenlessError(
            ErrorCode.PDF_CORRUPT, "A page could not be read.", stage=_STAGE, page=number
        ) from error

    lines = build_lines(text.glyphs, f"p{number}-l")
    raw_text = "\n".join(line.text for line, _ in lines)
    warnings: list[str] = []
    blocks = place_tables(
        build_blocks(lines, number), find_tables(drawings.rules, text.glyphs), number, warnings
    )
    has_text = bool(lines)
    if drawings.has_images:
        warnings.append("IMAGE_CONTENT_NOT_EXTRACTED" if has_text else "OCR_REQUIRED")
    if _is_mostly_graphics(drawings, text, width * height):
        warnings.append("OCR_RECOMMENDED")
    if text.unmapped or "\ufffd" in raw_text:
        warnings.append("UNMAPPED_CHARACTERS")
    if any("\ue000" <= char <= "\uf8ff" for char in raw_text):
        warnings.append("PRIVATE_USE_CHARACTERS")
    if not merged or not all(
        _is_extracted(field, text.glyphs, raw_text, to_page) for field in fields
    ):
        warnings.append("FORM_FIELDS_NOT_EXTRACTED")
    if text.outside:
        warnings.append("TEXT_OUTSIDE_PAGE_IGNORED")
    return Page(
        number=number,
        width=width,
        height=height,
        raw_text=raw_text,
        blocks=tuple(blocks),
        has_text=has_text,
        has_images=drawings.has_images,
        warnings=tuple(warnings),
        drawings=group_drawings(drawings.shapes, width, height),
        separators=_separators(drawings.rules),
    )


def _load_text(page: Any, objects: list[_Object]) -> Any:  # noqa: ANN401
    """The page's characters, including single ones that PDFium would skip without a trace.

    PDFium ignores a text object without width. A lone space has none, but neither has a lone
    symbol of a font that is not embedded, if the computer has no such glyph: then `x ≤ y` would
    lose its sign on some computers only. Drawing an outline gives the object a width.
    """
    flat = [(item, mode) for item, _ in objects for mode in _flat_text_mode(item)]
    if not flat:
        return page.get_textpage()
    symbols = _find_symbols(page, flat)
    _set_outlines([(item, mode) for item, mode in flat if _address(item) not in symbols], False)
    drawn = [(item, mode) for item, mode in flat if _address(item) in symbols]
    textpage = page.get_textpage()
    for item, mode in drawn:
        raw.FPDFTextObj_SetTextRenderMode(item, mode)  # later stages need the real mode
    return textpage


def _flat_text_mode(item: Any) -> Iterator[int]:  # noqa: ANN401
    """The render mode, if this is a text object that PDFium skips although it may have content.

    An embedded font without a shape for a character shows the reader nothing, so visible text
    in such fonts is left out. In the text layer of a scan it is the normal case.

    Text of size zero is left out too: some tools hide the source of a formula in it.
    """
    if raw.FPDFPageObj_GetType(item) != raw.FPDF_PAGEOBJ_TEXT:
        return
    left, bottom, right, top = (ctypes.c_float() for _ in range(4))
    raw.FPDFPageObj_GetBounds(item, left, bottom, right, top)
    if right.value - left.value >= _NO_WIDTH:
        return
    size, matrix = ctypes.c_float(), raw.FS_MATRIX()
    raw.FPDFTextObj_GetFontSize(item, size)
    raw.FPDFPageObj_GetMatrix(item, matrix)
    scale = math.sqrt(abs(matrix.a * matrix.d - matrix.b * matrix.c))
    if abs(size.value) * scale < _MIN_TEXT_SIZE:
        return
    mode = raw.FPDFTextObj_GetTextRenderMode(item)
    embedded = raw.FPDFFont_GetIsEmbedded(raw.FPDFTextObj_GetFont(item)) == 1
    if not embedded or mode == raw.FPDF_TEXTRENDERMODE_INVISIBLE:
        yield mode


def _find_symbols(page: Any, flat: list[tuple[Any, int]]) -> set[int | None]:  # noqa: ANN401
    """Outline all flat objects and return those that hold more than a space."""
    _set_outlines(flat, True)
    wanted = {_address(item) for item, _ in flat}
    textpage = page.get_textpage()
    try:
        return {
            owner
            for index in range(textpage.count_chars())
            if chr(raw.FPDFText_GetUnicode(textpage, index)).strip()
            and (owner := _address(raw.FPDFText_GetTextObject(textpage, index))) in wanted
        }
    finally:
        textpage.close()


def _set_outlines(items: list[tuple[Any, int]], drawn: bool) -> None:
    matrix = raw.FS_MATRIX()
    for item, mode in items:
        raw.FPDFPageObj_SetStrokeWidth(item, 1.0 if drawn else 0.0)
        raw.FPDFTextObj_SetTextRenderMode(
            item, raw.FPDF_TEXTRENDERMODE_FILL_STROKE if drawn else mode
        )
        raw.FPDFPageObj_GetMatrix(item, matrix)
        raw.FPDFPageObj_SetMatrix(item, matrix)  # makes PDFium measure the object again


def _is_mostly_graphics(drawings: _Drawings, text: _Text, page_area: float) -> bool:
    """A page that probably shows text which was not read, although it is not a plain scan.

    Either a full-page image with only a stamp or a title over it, or shapes without any text.
    A scan with an invisible text layer has been through OCR already.
    """
    visible = sum(len(glyph.text.strip()) for glyph in text.glyphs)
    if not visible:
        return drawings.has_figures and not drawings.has_images
    covered = drawings.image_area >= _SCAN_COVERAGE * page_area
    return covered and visible < _SPARSE_TEXT and not text.has_hidden


def _reading_rotation(objects: list[_Object], displayed: int) -> int:
    """The rotation that makes most text upright.

    It normally equals the page's own rotation. It differs for sideways tables and slides, whose
    lines could not be interpreted otherwise.
    """
    votes: Counter[int] = Counter()
    left, bottom, right, top = (ctypes.c_float() for _ in range(4))
    for item, outer in objects:
        if raw.FPDFPageObj_GetType(item) != raw.FPDF_PAGEOBJ_TEXT:
            continue
        a, b, *_ = _multiply(_matrix(item), outer)
        raw.FPDFPageObj_GetBounds(item, left, bottom, right, top)
        length = round(right.value - left.value + top.value - bottom.value)
        if abs(a) >= abs(b):
            votes[0 if a >= 0 else 180] += length
        else:
            votes[90 if b > 0 else 270] += length
    return votes.most_common(1)[0][0] if votes else displayed


def _page_transform(page: Any, rotation: int) -> tuple[_ToPage, float, float]:  # noqa: ANN401
    """Map PDF user space (origin bottom left) to the upright page (origin top left)."""
    x0, y0, x1, y1 = page.get_cropbox()
    transforms: dict[int, _ToPage] = {
        0: lambda x, y: (x - x0, y1 - y),
        90: lambda x, y: (y - y0, x - x0),
        180: lambda x, y: (x1 - x, y - y0),
        270: lambda x, y: (y1 - y, x1 - x),
    }
    width, height = x1 - x0, y1 - y0
    if rotation in (90, 270):
        width, height = height, width
    return transforms[rotation], width, height


def _box(to_page: _ToPage, x0: float, y0: float, x1: float, y1: float) -> BBox:
    (ax, ay), (bx, by) = to_page(x0, y0), to_page(x1, y1)
    return BBox(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))


def _content_order(objects: list[_Object]) -> dict[int | None, int]:
    """Order of the text objects in the page content.

    PDFium scrambles lines on rotated pages, so this order is used there. Elsewhere its own order
    is better: it also repairs text that the file draws from right to left.
    """
    return {
        _address(item): index
        for index, (item, _) in enumerate(objects)
        if raw.FPDFPageObj_GetType(item) == raw.FPDF_PAGEOBJ_TEXT
    }


def _read_glyphs(
    textpage: Any,  # noqa: ANN401
    content_order: dict[int | None, int],
    to_page: _ToPage,
    page_size: tuple[float, float],
    glyph_text: Callable[[str, int], str | None],
    is_guessed_dingbat: Callable[[str, str], bool],
) -> _Text:
    placed: list[tuple[int, Glyph]] = []
    width, height = page_size
    unmapped = outside = False
    box = raw.FS_RECTF()
    x, y = ctypes.c_double(), ctypes.c_double()
    spans: dict[int | None, _Span] = {}
    high_surrogate = ""
    for index in range(textpage.count_chars()):
        code = raw.FPDFText_GetUnicode(textpage, index)
        if raw.FPDFText_IsGenerated(textpage, index) == 1:
            # Line breaks are rebuilt from positions; a guessed space is kept as a hint.
            if code == 0x20 and placed:
                order, before = placed[-1]
                placed[-1] = (order, before._replace(space_after=True))
            continue
        if 0xD800 <= code <= 0xDBFF:
            high_surrogate = chr(code)
            continue
        if raw.FPDFText_IsHyphen(textpage, index) == 1:
            char = "-"  # reported as U+0002 at line ends
        elif 0xDC00 <= code <= 0xDFFF:
            pair = (high_surrogate + chr(code)).encode("utf-16-le", "surrogatepass")
            char = pair.decode("utf-16-le", "replace")
        else:
            char = chr(code) if code else "\ufffd"
        high_surrogate = ""
        if code == 0 or raw.FPDFText_HasUnicodeMapError(textpage, index) == 1:
            # PDFium returns the font's internal code here, which can look like text.
            recovered = glyph_text(_font(textpage, index)[0], code)
            if recovered is not None:
                char = recovered
            elif not "\ue000" <= char <= "\uf8ff":
                char = "\ufffd"
            unmapped = unmapped or recovered is None
        elif "\u2700" <= char <= "\u27bf" and is_guessed_dingbat(_font(textpage, index)[0], char):
            char, unmapped = "\ufffd", True  # PDFium guessed a dingbat from a glyph number

        raw.FPDFText_GetLooseCharBox(textpage, index, box)
        raw.FPDFText_GetCharOrigin(textpage, index, x, y)
        bbox = _box(to_page, box.left, box.bottom, box.right, box.top)
        if bbox.x1 <= 0 or bbox.y1 <= 0 or bbox.x0 >= width or bbox.y0 >= height:
            outside = outside or bool(char.strip())
            continue
        origin = to_page(x.value, y.value)
        if placed and (placed[-1][1].x, placed[-1][1].y) == origin and char.strip():
            # PDFium splits ligatures into letters that share one position.
            order, before = placed[-1]
            placed[-1] = (order, before._replace(text=before.text + char))
            continue
        owner = _address(raw.FPDFText_GetTextObject(textpage, index))
        span = spans.get(owner)
        if span is None:
            last = placed[-1][0] if placed else 0
            span = _span(textpage, index, to_page, content_order.get(owner, last))
            if owner is not None:
                spans[owner] = span
        glyph = Glyph(
            char, bbox, *origin, span.size, span.direction, span.style, hidden=span.hidden
        )
        placed.append((span.order, glyph))
    placed.sort(key=lambda item: item[0])  # stable: keeps the order inside each text object
    glyphs = [glyph for _, glyph in placed]
    has_hidden = any(glyph.hidden for glyph in glyphs)
    return _Text(_trust_spaces(glyphs), unmapped, outside, has_hidden)


def _trust_spaces(glyphs: list[Glyph]) -> list[Glyph]:
    """Mark OCR text that contains real spaces, so that small gaps are not taken for more."""
    hidden = [glyph for glyph in glyphs if glyph.hidden]
    spaces = sum(not glyph.text.strip() for glyph in hidden)
    if spaces >= _MIN_SPACE_SHARE * len(hidden):
        return glyphs
    return [glyph._replace(hidden=False) for glyph in glyphs]


def _address(handle: Any) -> int | None:  # noqa: ANN401
    return ctypes.cast(handle, ctypes.c_void_p).value


def _span(textpage: Any, index: int, to_page: _ToPage, order: int) -> _Span:  # noqa: ANN401
    matrix = raw.FS_MATRIX()
    raw.FPDFText_GetMatrix(textpage, index, matrix)
    (zero_x, zero_y), ahead = to_page(0.0, 0.0), to_page(matrix.a, matrix.b)
    dx, dy = ahead[0] - zero_x, ahead[1] - zero_y
    length = hypot(dx, dy) or 1.0
    size = raw.FPDFText_GetFontSize(textpage, index) * (hypot(matrix.c, matrix.d) or 1.0)
    direction = (dx / length, dy / length)
    owner = raw.FPDFText_GetTextObject(textpage, index)
    mode = raw.FPDFTextObj_GetTextRenderMode(owner) if owner else None
    hidden = mode == raw.FPDF_TEXTRENDERMODE_INVISIBLE
    return _Span(order, abs(size) or 1.0, direction, _style(textpage, index), hidden)


def _font(textpage: Any, index: int) -> tuple[str, int]:  # noqa: ANN401
    """Font name and descriptor flags."""
    name, flags = ctypes.create_string_buffer(128), ctypes.c_int()
    raw.FPDFText_GetFontInfo(textpage, index, name, len(name), flags)
    return name.value.decode("utf-8", "replace"), flags.value


def _style(textpage: Any, index: int) -> Style:  # noqa: ANN401
    text, flags = _font(textpage, index)
    return Style(
        font=text,
        bold=bool(flags & _FONT_FORCE_BOLD or _BOLD_NAME.search(text)),
        monospace=bool(flags & _FONT_FIXED_PITCH or _MONO_NAME.search(text)),
    )


def _read_drawings(objects: list[_Object], to_page: _ToPage) -> _Drawings:
    rules: list[Rule] = []
    shapes: list[tuple[BBox, bool]] = []
    has_images = has_figures = False
    image_area = 0.0
    for item, outer in objects:
        kind = raw.FPDFPageObj_GetType(item)
        if kind == raw.FPDF_PAGEOBJ_IMAGE:
            has_images = True
            a, b, c, d, e, f = _multiply(_matrix(item), outer)
            shapes.append((_unit_square((a, b, c, d, e, f), to_page), False))
            image_area += abs(a * d - b * c)  # an image fills the unit square
        elif kind == raw.FPDF_PAGEOBJ_PATH:
            found = list(_path_rules(item, _multiply(_matrix(item), outer), to_page))
            rules.extend(found)
            shapes.extend((_rule_box(rule), True) for rule in found)
            if not found and (box := _path_box(item, outer, to_page)) is not None:
                shapes.append((box, False))
            has_figures = has_figures or not found
    return _Drawings(rules, shapes, has_images, image_area, has_figures)


def _rule_box(rule: Rule) -> BBox:
    if rule.horizontal:
        return BBox(rule.start, rule.at, rule.end, rule.at)
    return BBox(rule.at, rule.start, rule.at, rule.end)


def _unit_square(matrix: _Matrix, to_page: _ToPage) -> BBox:
    """The box of an image, which fills the unit square of its matrix."""
    a, b, c, d, e, f = matrix
    corners = [to_page(a * x + c * y + e, b * x + d * y + f) for x in (0, 1) for y in (0, 1)]
    xs, ys = zip(*corners, strict=True)
    return BBox(min(xs), min(ys), max(xs), max(ys))


def _path_box(item: Any, outer: _Matrix, to_page: _ToPage) -> BBox | None:  # noqa: ANN401
    """The box of a visible path. PDFium reports it in the space of the enclosing form."""
    fill, stroke = ctypes.c_int(), ctypes.c_int()
    raw.FPDFPath_GetDrawMode(item, fill, stroke)
    if not fill.value and not stroke.value:
        return None
    left, bottom, right, top = (ctypes.c_float() for _ in range(4))
    if not raw.FPDFPageObj_GetBounds(item, left, bottom, right, top):
        return None
    width, height = right.value - left.value, top.value - bottom.value
    unit = (width, 0.0, 0.0, height, left.value, bottom.value)
    return _unit_square(_multiply(unit, outer), to_page)


def _separators(rules: list[Rule]) -> tuple[BBox, ...]:
    """Horizontal rules from top to bottom. Pages with very many are drawings."""
    boxes = sorted({_rule_box(r) for r in rules if r.horizontal and r.end - r.start >= _MIN_RULE})
    return tuple(sorted(boxes, key=lambda b: b.y0)) if len(boxes) <= MAX_DRAWINGS else ()


def _objects(page: Any) -> Iterator[_Object]:  # noqa: ANN401
    """Page objects with the matrix of the forms that contain them."""

    def walk(item: Any, outer: _Matrix, depth: int) -> Iterator[_Object]:  # noqa: ANN401
        if raw.FPDFPageObj_GetType(item) != raw.FPDF_PAGEOBJ_FORM:
            yield item, outer
        elif depth < _MAX_FORM_DEPTH:
            inner = _multiply(_matrix(item), outer)
            for index in range(raw.FPDFFormObj_CountObjects(item)):
                yield from walk(raw.FPDFFormObj_GetObject(item, index), inner, depth + 1)

    for index in range(raw.FPDFPage_CountObjects(page)):
        yield from walk(raw.FPDFPage_GetObject(page, index), _IDENTITY, 0)


def _matrix(item: Any) -> _Matrix:  # noqa: ANN401
    m = raw.FS_MATRIX()
    raw.FPDFPageObj_GetMatrix(item, m)
    return (m.a, m.b, m.c, m.d, m.e, m.f)


def _multiply(m: _Matrix, n: _Matrix) -> _Matrix:
    return (
        m[0] * n[0] + m[1] * n[2],
        m[0] * n[1] + m[1] * n[3],
        m[2] * n[0] + m[3] * n[2],
        m[2] * n[1] + m[3] * n[3],
        m[4] * n[0] + m[5] * n[2] + n[4],
        m[4] * n[1] + m[5] * n[3] + n[5],
    )


def _path_rules(item: Any, matrix: _Matrix, to_page: _ToPage) -> Iterator[Rule]:  # noqa: ANN401
    fill, stroke = ctypes.c_int(), ctypes.c_int()
    raw.FPDFPath_GetDrawMode(item, fill, stroke)
    if not fill.value and not stroke.value:
        return
    a, b, c, d, e, f = matrix
    x, y = ctypes.c_float(), ctypes.c_float()
    subpaths: list[list[tuple[float, float]]] = []
    for index in range(raw.FPDFPath_CountSegments(item)):
        segment = raw.FPDFPath_GetPathSegment(item, index)
        kind = raw.FPDFPathSegment_GetType(segment)
        if kind == raw.FPDF_SEGMENT_BEZIERTO:
            return  # curves are figures, not rules
        raw.FPDFPathSegment_GetPoint(segment, x, y)
        point = to_page(a * x.value + c * y.value + e, b * x.value + d * y.value + f)
        if kind == raw.FPDF_SEGMENT_MOVETO or not subpaths:
            subpaths.append([])
        subpaths[-1].append(point)
        if raw.FPDFPathSegment_GetClose(segment):
            subpaths[-1].append(subpaths[-1][0])
    for points in subpaths:
        if stroke.value:
            for (x0, y0), (x1, y1) in pairwise(points):
                yield from _rule(x0, y0, x1, y1)
        else:
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
            if min(x1 - x0, y1 - y0) <= _THIN:
                yield from _rule(x0, y0, x1, y1)
            elif all(_on_edge(p, (x0, y0, x1, y1)) for p in points):  # shading ends at a border
                for at in (y0, y1):
                    yield from _rule(x0, at, x1, at)
                for at in (x0, x1):
                    yield from _rule(at, y0, at, y1)


def _on_edge(point: tuple[float, float], box: tuple[float, float, float, float]) -> bool:
    x_distance = min(abs(point[0] - box[0]), abs(point[0] - box[2]))
    y_distance = min(abs(point[1] - box[1]), abs(point[1] - box[3]))
    return max(x_distance, y_distance) < 0.1


def _rule(x0: float, y0: float, x1: float, y1: float) -> Iterator[Rule]:
    width, height = abs(x1 - x0), abs(y1 - y0)
    if height <= _THIN < width:
        yield Rule(True, (y0 + y1) / 2, min(x0, x1), max(x0, x1))
    elif width <= _THIN < height:
        yield Rule(False, (x0 + x1) / 2, min(y0, y1), max(y0, y1))
