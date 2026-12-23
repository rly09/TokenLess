"""The answer of a worker process: a JSON document that is checked before use.

A worker that has read a hostile PDF may be under its control. Its answer is therefore plain data
(never pickle, which can run code), and every value is checked for type and range. File hash, file
size and parser name are not part of it: the parent process knows them already.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any

from tokenless_core.config import Limits
from tokenless_core.errors import ErrorCode
from tokenless_core.models import BBox, Drawing, Line, Page, Run, Script, SourceBlock
from tokenless_core.parsers._drawings import MAX_DRAWINGS

_VERSION = 2
_WARNING = re.compile(r"[A-Z_]{1,64}\Z")
_ID = re.compile(r"[A-Za-z0-9_.\-]{1,64}\Z")
_MIN_RESULT = 16 * 1024 * 1024
_BYTES_PER_CHAR = 32

# The only failures a worker may report. All others are decided by the parent process.
REPORTABLE = frozenset(
    {
        ErrorCode.PDF_ENCRYPTED,
        ErrorCode.PDF_CORRUPT,
        ErrorCode.PAGE_LIMIT_EXCEEDED,
        ErrorCode.TIME_LIMIT_EXCEEDED,
        ErrorCode.TEXT_LIMIT_EXCEEDED,
    }
)


class InvalidResponseError(Exception):
    """The answer does not have the agreed form. Carries no details, which may be content."""


def max_result_bytes(limits: Limits) -> int:
    """Upper limit of an answer. Real documents needed up to 19 bytes per character."""
    return _MIN_RESULT + _BYTES_PER_CHAR * limits.max_text_chars


def encode_pages(pages: tuple[Page, ...]) -> bytes:
    """Raises ValueError for coordinates that are not finite numbers."""
    return _dump({"version": _VERSION, "pages": [_page(page) for page in pages]})


def encode_error(code: ErrorCode, page: int | None) -> bytes:
    return _dump({"version": _VERSION, "error": [code.value, page]})


def _dump(value: object) -> bytes:
    return json.dumps(value, allow_nan=False, separators=(",", ":")).encode("ascii")


def _page(page: Page) -> list[object]:
    blocks = [
        [
            block.id,
            block.bbox,
            [
                [
                    line.id,
                    line.runs,
                    line.bbox,
                    line.font_size,
                    line.bold,
                    line.monospace,
                    line.horizontal,
                ]
                for line in block.lines
            ],
            block.table,
        ]
        for block in page.blocks
    ]
    return [
        page.number,
        page.width,
        page.height,
        page.raw_text,
        blocks,
        page.has_text,
        page.has_images,
        page.warnings,
        page.drawings,
        page.separators,
    ]


def decode(data: bytes, limits: Limits) -> tuple[Page, ...] | tuple[ErrorCode, int | None]:
    """The pages, or the reported error and its page number."""
    try:
        answer = json.loads(data)
        if not isinstance(answer, dict) or answer.get("version") != _VERSION:
            raise InvalidResponseError
        if answer.keys() == {"version", "error"}:
            return _read_error(answer["error"], limits)
        if answer.keys() != {"version", "pages"}:
            raise InvalidResponseError
        return _read_pages(answer["pages"], limits)
    except (ValueError, TypeError, RecursionError, OverflowError):
        raise InvalidResponseError from None


def _read_error(value: Any, limits: Limits) -> tuple[ErrorCode, int | None]:  # noqa: ANN401
    name, page = _list(value)
    code = ErrorCode(_text(name))
    if code not in REPORTABLE:
        raise InvalidResponseError
    if page is not None and not 1 <= _integer(page) <= limits.max_pages:
        raise InvalidResponseError
    return code, page


def _read_pages(value: Any, limits: Limits) -> tuple[Page, ...]:  # noqa: ANN401
    items = _list(value)
    if not 1 <= len(items) <= limits.max_pages:
        raise InvalidResponseError
    pages = tuple(_read_page(item, number) for number, item in enumerate(items, 1))
    if sum(len(page.raw_text) for page in pages) > limits.max_text_chars:
        raise InvalidResponseError
    return pages


def _read_page(value: Any, expected: int) -> Page:  # noqa: ANN401
    number, width, height, raw_text, blocks, has_text, has_images, *rest = _list(value)
    warnings, drawings, separators = rest
    if _integer(number) != expected:
        raise InvalidResponseError
    return Page(
        number=number,
        width=_number(width),
        height=_number(height),
        raw_text=_text(raw_text),
        blocks=tuple(_read_block(block, number) for block in _list(blocks)),
        has_text=_flag(has_text),
        has_images=_flag(has_images),
        warnings=tuple(_matching(_WARNING, item) for item in _list(warnings)),
        drawings=tuple(_read_drawing(item) for item in _limited(drawings)),
        separators=tuple(_read_bbox(item) for item in _limited(separators)),
    )


def _read_drawing(value: Any) -> Drawing:  # noqa: ANN401
    bbox, ruled = _list(value)
    return Drawing(_read_bbox(bbox), _flag(ruled))


def _limited(value: Any) -> list[Any]:  # noqa: ANN401
    """A list whose length bounds the work of later stages."""
    items = _list(value)
    if len(items) > MAX_DRAWINGS:
        raise InvalidResponseError
    return items


def _read_block(value: Any, page_number: int) -> SourceBlock:  # noqa: ANN401
    name, bbox, lines, table = _list(value)
    return SourceBlock(
        id=_matching(_ID, name),
        page_number=page_number,
        bbox=_read_bbox(bbox),
        lines=tuple(_read_line(line) for line in _list(lines)),
        table=None
        if table is None
        else tuple(tuple(_text(cell) for cell in _list(row)) for row in _list(table)),
    )


def _read_line(value: Any) -> Line:  # noqa: ANN401
    name, runs, bbox, font_size, bold, monospace, horizontal = _list(value)
    return Line(
        id=_matching(_ID, name),
        runs=tuple(_read_run(run) for run in _list(runs)),
        bbox=_read_bbox(bbox),
        font_size=_number(font_size),
        bold=_flag(bold),
        monospace=_flag(monospace),
        horizontal=_flag(horizontal),
    )


def _read_run(value: Any) -> Run:  # noqa: ANN401
    text, script = _list(value)
    return Run(_text(text), Script(_text(script)))


def _read_bbox(value: Any) -> BBox:  # noqa: ANN401
    x0, y0, x1, y1 = _list(value)
    return BBox(_number(x0), _number(y0), _number(x1), _number(y1))


def _list(value: Any) -> list[Any]:  # noqa: ANN401
    if not isinstance(value, list):
        raise InvalidResponseError
    return value


def _text(value: Any) -> str:  # noqa: ANN401
    if not isinstance(value, str):
        raise InvalidResponseError
    return value


def _matching(pattern: re.Pattern[str], value: Any) -> str:  # noqa: ANN401
    text = _text(value)
    if not pattern.match(text):
        raise InvalidResponseError
    return text


def _flag(value: Any) -> bool:  # noqa: ANN401
    if not isinstance(value, bool):
        raise InvalidResponseError
    return value


def _integer(value: Any) -> int:  # noqa: ANN401
    if not isinstance(value, int) or isinstance(value, bool):
        raise InvalidResponseError
    return value


def _number(value: Any) -> float:  # noqa: ANN401
    if not isinstance(value, int | float) or isinstance(value, bool) or not math.isfinite(value):
        raise InvalidResponseError
    return value
