"""Controls the process that draws pages, and starts a new one if it fails (ADR-023)."""

from __future__ import annotations

import contextlib
import json
import multiprocessing
import threading
import time
from collections import OrderedDict
from collections.abc import Hashable
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

from tokenless_core import Limits
from tokenless_core.isolation import confined
from tokenless_core.log import log_event
from tokenless_desktop.errors import AppError, AppErrorCode
from tokenless_desktop.rendering import _worker
from tokenless_desktop.rendering.locate import PageText

_SECONDS = 30.0  # for one page; a page that needs longer is given up
_START_SECONDS = 60.0
_MAX_JSON = 64 * 1024 * 1024
_MAX_PNG = 128 * 1024 * 1024
_CACHE_BYTES = 96 * 1024 * 1024
_TEXT_PAGES = 64
_MESSAGES = {
    "no_page": "The document has no such page.",
    "unreadable": "This page could not be read. The PDF may be damaged or protected.",
}
_FAILED = "This page could not be drawn. It may be damaged or need too much memory."
_CONTEXT = multiprocessing.get_context("spawn")


class PageRenderer:
    """One worker and one request at a time. Safe to use from several threads.

    Pictures are kept in memory only, so that no page of a deleted document stays on the disk.
    """

    def __init__(self, limits: Limits | None = None, seconds: float = _SECONDS) -> None:
        self._limits = limits or Limits()
        self._seconds = seconds
        self._lock = threading.Lock()
        self._process: Any = None
        self._connection: Connection | None = None
        self._confinement = contextlib.ExitStack()
        self._pictures: OrderedDict[Hashable, bytes] = OrderedDict()
        self._texts: OrderedDict[Hashable, PageText] = OrderedDict()
        self._layouts: dict[Path, list[tuple[float, float]]] = {}

    def layout(self, path: Path) -> list[tuple[float, float]]:
        """Width and height of every page, in points."""
        with self._lock:
            if path not in self._layouts:
                answer = self._ask(path, "layout", max_pages=self._limits.max_pages)
                self._layouts[path] = _checked_sizes(answer)
            return self._layouts[path]

    def picture(self, path: Path, page: int, width: int) -> bytes:
        """A PNG of a page, `width` pixels wide unless that would be too large."""
        key = (path, page, width)
        with self._lock:
            if key not in self._pictures:
                self._pictures[key] = self._ask(path, "picture", page=page, width=width)
                while sum(map(len, self._pictures.values())) > _CACHE_BYTES:
                    if len(self._pictures) == 1:
                        break
                    self._pictures.popitem(last=False)
            self._pictures.move_to_end(key)
            return self._pictures[key]

    def text(self, path: Path, page: int) -> PageText:
        key = (path, page)
        with self._lock:
            if key not in self._texts:
                self._texts[key] = _checked_text(self._ask(path, "text", page=page))
                if len(self._texts) > _TEXT_PAGES:
                    self._texts.popitem(last=False)
            self._texts.move_to_end(key)
            return self._texts[key]

    def forget(self, path: Path) -> None:
        """Close a file and drop what is known about it. Windows cannot delete an open file."""
        with self._lock:
            self._layouts.pop(path, None)
            for cache in (self._pictures, self._texts):
                for key in [key for key in cache if isinstance(key, tuple) and key[0] == path]:
                    del cache[key]
            if self._process is not None:
                with contextlib.suppress(AppError):
                    self._ask(path, "close")

    def close(self) -> None:
        with self._lock:
            self._stop()

    def _ask(self, path: Path, do: str, **details: int) -> Any:  # noqa: ANN401 - checked later
        request = json.dumps({"do": do, "path": str(path), **details}).encode()
        while True:
            reused = self._process is not None
            started = time.monotonic()
            try:
                return self._exchange(request, do)
            except (OSError, EOFError, ValueError, RuntimeError):
                self._stop()
                # A worker that has served for long may just have reached its processor time.
                if reused and time.monotonic() - started < self._seconds:
                    continue
                log_event("render_failed", stage=do)
                raise _unavailable(_FAILED) from None

    def _exchange(self, request: bytes, do: str) -> Any:  # noqa: ANN401
        if self._process is None:
            self._start()
            seconds = _START_SECONDS + self._seconds
        else:
            seconds = self._seconds
        connection, process = self._connection, self._process
        assert connection is not None  # noqa: S101 - set by `_start`
        # Killing the worker ends every wait below with an EOFError.
        timer = threading.Timer(seconds, process.kill)
        timer.daemon = True
        timer.start()
        try:
            connection.send_bytes(request)
            answer = json.loads(connection.recv_bytes(_MAX_JSON))
            if not isinstance(answer, dict):
                raise ValueError
            if answer.get("ok") is not True:
                raise _unavailable(_MESSAGES.get(str(answer.get("reason")), _FAILED))
            return connection.recv_bytes(_MAX_PNG) if do == "picture" else answer
        finally:
            timer.cancel()

    def _start(self) -> None:
        ours, theirs = _CONTEXT.Pipe()
        process = _CONTEXT.Process(
            target=_worker.run,
            args=(theirs, self._limits.max_memory_bytes),
            name="tokenless-renderer",
            daemon=True,
        )
        process.start()
        theirs.close()
        self._process, self._connection = process, ours
        assert process.pid is not None  # noqa: S101 - it has been started
        self._confinement = contextlib.ExitStack()
        self._confinement.enter_context(confined(process.pid, self._limits.max_memory_bytes))
        ours.send_bytes(b"go")

    def _stop(self) -> None:
        if self._process is not None:
            self._process.kill()
            self._process.join(5)
        if self._connection is not None:
            self._connection.close()
        self._confinement.close()
        self._process = self._connection = None


def _checked_sizes(answer: dict[str, Any]) -> list[tuple[float, float]]:
    try:
        return [(float(width), float(height)) for width, height in answer["sizes"]]
    except (KeyError, TypeError, ValueError):
        raise _unavailable(_FAILED) from None


def _checked_text(answer: dict[str, Any]) -> PageText:
    chars, boxes = answer.get("chars"), answer.get("boxes")
    if (
        not isinstance(chars, str)
        or not isinstance(boxes, list)
        or len(boxes) != 4 * len(chars)
        or not all(type(value) is int and 0 <= value <= _worker.GRID for value in boxes)
    ):
        raise _unavailable(_FAILED)
    return PageText(chars, tuple(boxes))


def _unavailable(message: str) -> AppError:
    return AppError(AppErrorCode.PAGE_UNAVAILABLE, message)
