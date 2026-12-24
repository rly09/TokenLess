"""The process that draws pages. The only module of the application that loads PDFium.

Requests are JSON. Each answer is one JSON message, and for a picture one more with the PNG.
Never pickle: a hijacked worker could run code in the application with it.
"""

from __future__ import annotations

import ctypes
import json
import multiprocessing
import os
import struct
import sys
import threading
import zlib
from multiprocessing.connection import Connection
from typing import Any

from tokenless_core.integration import limit_this_process

GRID = 10_000  # positions are integers from 0 to this, relative to the page
MAX_PAGE_CHARS = 200_000
_MAX_PIXELS = 24_000_000
_OPEN_DOCUMENTS = 4
_CPU_SECONDS = 3600.0  # the application starts a new worker when this one has used them


def run(connection: Connection, memory_bytes: int) -> None:
    """Entry point. Ends with the application, or when a request cannot be answered."""
    try:
        _detach()
        connection.recv_bytes()  # the parent has set its limits
        threading.Thread(target=_end_with_parent, daemon=True).start()
        limit_this_process(memory_bytes, _CPU_SECONDS, 0)
        _serve(connection)
    finally:
        os._exit(0)  # also after an error, whose text could have content


def _serve(connection: Connection) -> None:
    documents: dict[str, Any] = {}
    while True:
        request = json.loads(connection.recv_bytes())
        path = request["path"]
        if request["do"] == "close":
            if path in documents:
                documents.pop(path).close()
            _answer(connection, {"ok": True})
            continue
        payload = None
        try:
            if path not in documents:
                while len(documents) >= _OPEN_DOCUMENTS:
                    documents.pop(next(iter(documents))).close()
                documents[path] = _open(path)
            answer, payload = _work(documents[path], request)
        except _RefusedError as refused:
            answer = {"ok": False, "reason": str(refused)}
        _answer(connection, answer)
        if payload is not None:
            connection.send_bytes(payload)


def _answer(connection: Connection, answer: dict[str, Any]) -> None:
    connection.send_bytes(json.dumps(answer).encode())


class _RefusedError(Exception):
    """With a fixed word, which the application turns into a message."""


def _open(path: str) -> Any:  # noqa: ANN401 - pypdfium2 is untyped
    import pypdfium2

    try:
        document = pypdfium2.PdfDocument(path)
    except pypdfium2.PdfiumError as error:
        raise _RefusedError("unreadable") from error
    document.init_forms()  # draws the content of filled-in fields; scripts are not supported
    return document


def _work(document: Any, request: dict[str, Any]) -> tuple[dict[str, Any], bytes | None]:  # noqa: ANN401
    import pypdfium2

    try:
        if request["do"] == "layout":
            sizes = [
                [round(side, 2) for side in document.get_page_size(index)]
                for index in range(min(len(document), request["max_pages"]))
            ]
            return {"ok": True, "sizes": sizes}, None
        index = request["page"] - 1
        if not 0 <= index < len(document):
            raise _RefusedError("no_page")
        page = document[index]
        try:
            if request["do"] == "text":
                return {"ok": True, **_text(page)}, None
            return {"ok": True}, _picture(page, request["width"])
        finally:
            page.close()
    except pypdfium2.PdfiumError as error:
        raise _RefusedError("unreadable") from error


def _picture(page: Any, width: int) -> bytes:  # noqa: ANN401
    points_wide, points_high = page.get_size()
    if points_wide <= 0 or points_high <= 0:
        raise _RefusedError("unreadable")
    scale = width / points_wide
    pixels = scale * scale * points_wide * points_high
    if pixels > _MAX_PIXELS:
        scale *= (_MAX_PIXELS / pixels) ** 0.5
    bitmap = page.render(scale=scale, rev_byteorder=True, prefer_bgrx=False)
    try:
        return _png(
            bytes(bitmap.buffer), bitmap.width, bitmap.height, bitmap.stride, bitmap.n_channels
        )
    finally:
        bitmap.close()


def _png(data: bytes, width: int, height: int, stride: int, channels: int) -> bytes:
    """A PNG file without filters. The standard library is enough, and it is fast."""
    row = width * channels
    rows = b"".join(b"\0" + data[at : at + row] for at in range(0, height * stride, stride))
    kind = {1: 0, 3: 2, 4: 6}[channels]

    def chunk(name: bytes, body: bytes) -> bytes:
        return (
            struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, kind, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows, 1))
        + chunk(b"IEND", b"")
    )


def _text(page: Any) -> dict[str, Any]:  # noqa: ANN401
    """Every character with its box. The box of a line break or a missing glyph can be empty."""
    import pypdfium2.raw as raw

    to_grid = _grid(page, raw)
    textpage = page.get_textpage()
    try:
        chars: list[str] = []
        boxes: list[int] = []
        box = raw.FS_RECTF()
        for index in range(min(max(0, textpage.count_chars()), MAX_PAGE_CHARS)):
            code = raw.FPDFText_GetUnicode(textpage, index)
            usable = 0 < code < 0x110000 and not 0xD800 <= code < 0xE000
            chars.append(chr(code) if usable else "\ufffd")
            if raw.FPDFText_GetLooseCharBox(textpage, index, box):
                boxes.extend(to_grid(box.left, box.bottom, box.right, box.top))
            else:
                boxes.extend((0, 0, 0, 0))
        return {"chars": "".join(chars), "boxes": boxes}
    finally:
        textpage.close()


def _grid(page: Any, raw: Any) -> Any:  # noqa: ANN401
    """Map PDF coordinates to the drawn page, with its rotation and crop box."""

    def point(x: float, y: float) -> tuple[int, int]:
        across, down = ctypes.c_int(), ctypes.c_int()
        raw.FPDF_PageToDevice(page, 0, 0, GRID * 10, GRID * 10, 0, x, y, across, down)
        return across.value, down.value

    # The mapping is linear, so three points describe it. A long way apart, to keep it exact.
    far = 1000.0
    x0, y0 = point(0, 0)
    ax, ay = ((end - start) / far / 10 for end, start in zip(point(far, 0), (x0, y0), strict=True))
    bx, by = ((end - start) / far / 10 for end, start in zip(point(0, far), (x0, y0), strict=True))

    def convert(left: float, bottom: float, right: float, top: float) -> tuple[int, ...]:
        across = [x0 / 10 + ax * x + bx * y for x, y in ((left, bottom), (right, top))]
        down = [y0 / 10 + ay * x + by * y for x, y in ((left, bottom), (right, top))]
        corners = (min(across), min(down), max(across), max(down))
        return tuple(max(0, min(GRID, round(value))) for value in corners)

    return convert


def _detach() -> None:
    null = os.open(os.devnull, os.O_RDWR)
    for descriptor in (0, 1, 2):
        os.dup2(null, descriptor)
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: PTH123, SIM115


def _end_with_parent() -> None:
    parent = multiprocessing.parent_process()
    if parent is not None:
        parent.join()
        os._exit(0)
