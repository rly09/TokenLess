"""The code that runs in a worker process. It reads one PDF, writes one answer and ends."""

from __future__ import annotations

import hashlib
import multiprocessing
import os
import shutil
import signal
import sys
import threading
from collections.abc import Callable
from multiprocessing.connection import Connection
from pathlib import Path

from tokenless_core.config import Limits
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.intake import SourceFile
from tokenless_core.parsers._os_limits import limit_this_process
from tokenless_core.parsers._wire import (
    REPORTABLE,
    encode_error,
    encode_pages,
    max_result_bytes,
)
from tokenless_core.parsers.base import Parser

INPUT_NAME = "input.pdf"
RESULT_NAME = "result.json"
# Python itself uses 1 if a process fails before `run` is reached.
EXIT_NOT_STARTED = 1
EXIT_PARSER_FAILED = 70
EXIT_OUT_OF_MEMORY = 71
EXIT_NO_LIMITS = 72


def create_pdfium_parser() -> Parser:
    from tokenless_core.parsers.pdfium_parser import PdfiumParser

    return PdfiumParser()


def run(gate: Connection, folder: str, limits: Limits, create_parser: Callable[[], Parser]) -> None:
    """Entry point. Never lets an exception escape, because its text could contain content."""
    code = EXIT_PARSER_FAILED
    failure: BaseException | None = None
    try:
        _detach_from_terminal()
        gate.recv_bytes()  # opened once the parent has set its limits
        # Started first: on Linux the limit on processes counts threads too.
        threading.Thread(target=_end_with_parent, args=(folder,), daemon=True).start()
        code = _work(Path(folder), limits, create_parser)
    except MemoryError:
        code = EXIT_OUT_OF_MEMORY
    except BaseException as error:  # reported through the exit code
        failure = error
    try:
        # Also covers an end of the parent before the thread was started, or while it had no turn.
        parent = multiprocessing.parent_process()
        if isinstance(failure, EOFError) or (parent is not None and not parent.is_alive()):
            shutil.rmtree(folder, ignore_errors=True)
    finally:
        # Also if memory is exhausted here. Skips the clean-up of libraries, which a damaged file
        # may have left in a bad state.
        os._exit(code)


def _work(folder: Path, limits: Limits, create_parser: Callable[[], Parser]) -> int:
    result_limit = max_result_bytes(limits)
    try:
        limit_this_process(limits.max_memory_bytes, limits.max_seconds, result_limit)
    except (OSError, ValueError):
        return EXIT_NO_LIMITS
    path = folder / INPUT_NAME
    data = path.read_bytes()
    path.unlink()  # the copy exists only as long as it is needed
    answer = _parse(data, limits, create_parser)
    if len(answer) > result_limit:
        answer = encode_error(ErrorCode.TEXT_LIMIT_EXCEEDED, None)
    (folder / RESULT_NAME).write_bytes(answer)
    return 0


def _parse(data: bytes, limits: Limits, create_parser: Callable[[], Parser]) -> bytes:
    source = SourceFile(data=data, content_hash=hashlib.sha256(data).hexdigest())
    try:
        pages = create_parser().parse(source, limits).pages
    except TokenlessError as error:
        if error.code not in REPORTABLE:
            raise
        return encode_error(error.code, error.page)
    try:
        return encode_pages(pages)
    except ValueError:  # a coordinate is infinite or not a number
        return encode_error(ErrorCode.PDF_CORRUPT, None)


def _detach_from_terminal() -> None:
    """Libraries may print warnings that quote the document. The parent handles Ctrl+C."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    null = os.open(os.devnull, os.O_RDWR)
    for descriptor in (0, 1, 2):
        os.dup2(null, descriptor)
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: PTH123, SIM115


def _end_with_parent(folder: str) -> None:
    """If the application is killed, stop at once and delete the temporary files."""
    parent = multiprocessing.parent_process()
    if parent is not None:
        parent.join()
        shutil.rmtree(folder, ignore_errors=True)
        os._exit(EXIT_PARSER_FAILED)
