"""Pages, marks and text search for the reader."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from tokenless_desktop.errors import AppError, invalid
from tokenless_desktop.rendering import PageRenderer, PageText, Rect, find_text, locate_passage
from tokenless_desktop.rendering.locate import count_text, text_lines
from tokenless_desktop.services.library import Library

_WIDTHS = (400, 600, 800, 1000, 1300, 1600, 2000, 2600, 3200)
_MAX_PAGES_TO_MARK = 20
_MAX_FIND = 200


class Reader:
    def __init__(self, library: Library, renderer: PageRenderer) -> None:
        self._library = library
        self._renderer = renderer

    def layout(self, document_id: str) -> list[tuple[float, float]]:
        return self._renderer.layout(self._path(document_id))

    def picture(self, document_id: str, page: int, width: int) -> bytes:
        """Rounded up to one of a few widths, so that zooming can reuse pictures."""
        allowed = next((item for item in _WIDTHS if item >= width), _WIDTHS[-1])
        return self._renderer.picture(self._path(document_id), page, allowed)

    def lines(self, document_id: str, page: int) -> list[tuple[str, Rect]]:
        """The text of a page with positions, so that it can be selected and copied."""
        return text_lines(self._text(document_id, page))

    def marks(
        self, document_id: str, spans: Sequence[tuple[int, str]]
    ) -> tuple[dict[int, list[Rect]], bool]:
        """Where a passage is on its pages, and whether all of it was found."""
        pages = sorted({page for page, _ in spans})[:_MAX_PAGES_TO_MARK]
        marks: dict[int, list[Rect]] = {}
        complete = True
        for page in pages:
            try:
                text = self._text(document_id, page)
            except AppError:
                complete = False
                continue
            rects, whole = locate_passage(text, [part for at, part in spans if at == page])
            marks[page] = rects
            complete = complete and whole and bool(rects)
        return marks, complete

    def find(self, document_id: str, wanted: str) -> list[tuple[int, int]]:
        """Pages that contain a text, with the number of times. Needs the index."""
        _check_find(wanted)
        index = self._library.load_index(self._library.document(document_id))
        counts = ((page.number, count_text(page.raw_text, wanted)) for page in index.pages)
        return [(number, count) for number, count in counts if count]

    def find_on_page(self, document_id: str, page: int, wanted: str) -> list[list[Rect]]:
        _check_find(wanted)
        return find_text(self._text(document_id, page), wanted)

    def _text(self, document_id: str, page: int) -> PageText:
        return self._renderer.text(self._path(document_id), page)

    def _path(self, document_id: str) -> Path:
        return self._library.path(self._library.document(document_id))


def _check_find(wanted: str) -> None:
    if not wanted.strip() or len(wanted) > _MAX_FIND:
        raise invalid(f"Type between 1 and {_MAX_FIND} characters to find.")
