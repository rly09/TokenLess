"""Runs a parser in a separate process with enforced limits (ADR-013).

One process per document: it gets a private folder with a copy of the PDF, writes one answer file
there and ends. The parent waits for the process to end and never reads from it before that, so a
hanging worker cannot block it. Safe to use from several threads.
"""

from __future__ import annotations

import contextlib
import multiprocessing
import os
import signal
import stat
import tempfile
import threading
import time
from collections.abc import Callable
from importlib.metadata import version
from multiprocessing.connection import wait
from multiprocessing.context import SpawnProcess
from pathlib import Path

from tokenless_core.config import Limits
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.intake import SourceFile
from tokenless_core.log import log_event
from tokenless_core.models import Document, Page
from tokenless_core.parsers import _worker
from tokenless_core.parsers._os_limits import confined
from tokenless_core.parsers._wire import InvalidResponseError, decode, max_result_bytes
from tokenless_core.parsers.base import Parser

_STAGE = "extraction"
_REAP_SECONDS = 10.0  # for the system to remove a process that has ended or was killed
# `spawn` works on every platform and copies neither threads nor memory of the application.
_CONTEXT = multiprocessing.get_context("spawn")
# multiprocessing keeps a list of all children and is not safe when threads start them at once.
_START_LOCK = threading.Lock()


class IsolatedParser:
    """A `Parser` whose work is done in a worker process.

    The number of simultaneous workers is not limited: whoever calls `parse` from several threads
    decides it, and each worker may use up to `Limits.max_memory_bytes` (docs/issues/0002).

    `create_parser` is called in the worker, so it must be importable from a module.
    `parser_id` must name the parser it creates.
    """

    def __init__(
        self,
        create_parser: Callable[[], Parser] = _worker.create_pdfium_parser,
        parser_id: str | None = None,
    ) -> None:
        self._create_parser = create_parser
        self._parser_id = parser_id or f"pypdfium2-{version('pypdfium2')}"

    @property
    def parser_id(self) -> str:
        return self._parser_id

    def parse(self, source: SourceFile, limits: Limits) -> Document:
        deadline = time.monotonic() + limits.max_seconds
        try:
            # Only the owner can open this folder. The names in it are fixed, never the user's.
            temporary = tempfile.TemporaryDirectory(prefix="tokenless-", ignore_cleanup_errors=True)
        except OSError as error:
            raise _failure(ErrorCode.WORKER_START_FAILED, limits) from error
        with temporary as name:
            folder = Path(name)
            try:
                (folder / _worker.INPUT_NAME).write_bytes(source.data)
            except OSError as error:
                raise _failure(ErrorCode.WORKER_START_FAILED, limits) from error
            self._run_worker(folder, limits, deadline)
            answer = _read_answer(folder / _worker.RESULT_NAME, limits)
        if folder.exists():
            log_event("temporary_files_left", stage=_STAGE)
        return Document(
            content_hash=source.content_hash,
            size_bytes=source.size_bytes,
            parser=self.parser_id,
            pages=answer,
        )

    def _run_worker(self, folder: Path, limits: Limits, deadline: float) -> None:
        """Return if the worker ended normally. In every case it no longer runs afterwards."""
        gate, opener = _CONTEXT.Pipe(duplex=False)
        process = _CONTEXT.Process(
            target=_worker.run,
            args=(gate, str(folder), limits, self._create_parser),
            name="tokenless-parser",
            daemon=True,
        )
        with gate, opener:
            try:
                with _START_LOCK:
                    process.start()
            # RuntimeError and AssertionError: not allowed at this point of the application.
            except (OSError, RuntimeError, AssertionError) as error:
                raise _failure(ErrorCode.WORKER_START_FAILED, limits) from error
            try:
                exit_code = _supervise(process, opener.send_bytes, limits, deadline)
            finally:
                _stop(process)
        if exit_code != 0:
            code = _meaning(exit_code)
            log_event("worker_failed", code=code.value, exit_code=exit_code)
            raise _failure(code, limits)


def _supervise(
    process: SpawnProcess, open_gate: Callable[[bytes], None], limits: Limits, deadline: float
) -> int:
    assert process.pid is not None  # noqa: S101 - it has been started
    try:
        with confined(process.pid, limits.max_memory_bytes):
            open_gate(b"go")
            if not wait([process.sentinel], max(0.0, deadline - time.monotonic())):
                log_event("worker_stopped", code=ErrorCode.TIME_LIMIT_EXCEEDED.value)
                raise _failure(ErrorCode.TIME_LIMIT_EXCEEDED, limits)
    except OSError as error:
        # Either the worker has ended already, and its exit code tells why, or there are no limits.
        if not wait([process.sentinel], 1.0):
            raise _failure(ErrorCode.WORKER_START_FAILED, limits) from error
    return _exit_code(process)


def _stop(process: SpawnProcess) -> None:
    with _START_LOCK:
        process.kill()  # cannot be ignored, unlike terminate(); no effect after the end
    _exit_code(process)
    with _START_LOCK, contextlib.suppress(ValueError):  # the system has still not removed it
        process.close()


def _exit_code(process: SpawnProcess) -> int:
    """The exit code of a process that has ended or was killed."""
    deadline = time.monotonic() + _REAP_SECONDS
    while time.monotonic() < deadline:
        with _START_LOCK:
            process.join(0.05)
            code = process.exitcode
        if code is not None:
            return code
    return _worker.EXIT_PARSER_FAILED


def _meaning(exit_code: int) -> ErrorCode:
    if exit_code == _worker.EXIT_OUT_OF_MEMORY:
        return ErrorCode.MEMORY_LIMIT_EXCEEDED
    if exit_code in (_worker.EXIT_NOT_STARTED, _worker.EXIT_NO_LIMITS):
        return ErrorCode.WORKER_START_FAILED
    if exit_code == -getattr(signal, "SIGXCPU", 0):
        return ErrorCode.TIME_LIMIT_EXCEEDED
    return ErrorCode.WORKER_CRASHED


def _read_answer(path: Path, limits: Limits) -> tuple[Page, ...]:
    limit = max_result_bytes(limits)
    try:
        data = _read_regular_file(path, limit)
        answer = decode(data, limits)
    except (OSError, InvalidResponseError):
        log_event("worker_failed", code=ErrorCode.WORKER_INVALID_RESPONSE.value)
        raise _failure(ErrorCode.WORKER_INVALID_RESPONSE, limits) from None
    if isinstance(answer[0], ErrorCode):
        code, page = answer
        raise _failure(code, limits, page)
    return answer


def _read_regular_file(path: Path, limit: int) -> bytes:
    """Do not follow a link or wait for a pipe that a hijacked worker may have put there."""
    flags = os.O_RDONLY
    for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY"):
        flags |= getattr(os, name, 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise InvalidResponseError
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise InvalidResponseError
    return data


def _failure(code: ErrorCode, limits: Limits, page: int | None = None) -> TokenlessError:
    """Every text is written here. Nothing that a worker says is shown to the user."""
    messages = {
        ErrorCode.PDF_ENCRYPTED: "The PDF is password protected.",
        ErrorCode.PDF_CORRUPT: "The PDF is damaged and could not be read.",
        ErrorCode.PAGE_LIMIT_EXCEEDED: f"The PDF has more pages than the limit of "
        f"{limits.max_pages}.",
        ErrorCode.TIME_LIMIT_EXCEEDED: f"Extraction was stopped at the time limit of "
        f"{limits.max_seconds:g} seconds.",
        ErrorCode.MEMORY_LIMIT_EXCEEDED: f"Extraction needed more memory than the limit of "
        f"{limits.max_memory_bytes // 1024**2} MiB.",
        ErrorCode.TEXT_LIMIT_EXCEEDED: f"The PDF has more text than the limit of "
        f"{limits.max_text_chars} characters.",
        ErrorCode.WORKER_START_FAILED: "The process that reads PDFs could not be started. The "
        "folder for temporary files must be writable. A "
        'script must call TokenLess under `if __name__ == "__main__":`, and not from a '
        "multiprocessing pool.",
        ErrorCode.WORKER_CRASHED: "The process that reads PDFs ended unexpectedly. The file may "
        "be damaged, or it may need more memory than is allowed.",
        ErrorCode.WORKER_INVALID_RESPONSE: "The process that reads PDFs gave an invalid answer, "
        "which was discarded.",
    }
    return TokenlessError(
        code,
        messages[code],
        stage=_STAGE,
        retryable=code is ErrorCode.WORKER_START_FAILED,
        page=page,
    )
