"""Parsers that misbehave inside a worker process. They must be importable from there."""

from __future__ import annotations

import ctypes
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path
from threading import Barrier
from typing import NoReturn

from tokenless_core import ErrorCode, Limits, TokenlessError
from tokenless_core.intake import SourceFile
from tokenless_core.models import Document, Page
from tokenless_core.parsers import _worker

SECRET = "patient-smith /private/path"  # noqa: S105 - must not appear in any error


class Fake:
    parser_id = "fake"

    def parse(self, source: SourceFile, limits: Limits) -> Document:
        self.act()
        page = Page(1, 10.0, 10.0, "done", (), has_text=True, has_images=False)
        return Document(source.content_hash, source.size_bytes, self.parser_id, (page,))

    def act(self) -> None: ...


class Hanging(Fake):
    """Reports its process ID, then waits forever and ignores the polite signal to stop."""

    def __init__(self, pid_file: Path) -> None:
        self._pid_file = pid_file

    def act(self) -> None:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        temporary = self._pid_file.with_suffix(".part")
        temporary.write_text(str(os.getpid()), encoding="ascii")
        temporary.replace(self._pid_file)  # visible only when complete
        threading.Event().wait()


class Greedy(Fake):
    def act(self) -> None:
        held = []
        while True:
            held.append(b"x" * (16 * 1024 * 1024))


class Segfault(Fake):
    def act(self) -> None:
        ctypes.string_at(0)


class Aborting(Fake):
    def act(self) -> None:
        os.abort()


class Killed(Fake):
    def act(self) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        threading.Event().wait()


class SilentExit(Fake):
    """Ends as if all was well, but leaves no answer."""

    def act(self) -> None:
        os._exit(0)


class Raising(Fake):
    def act(self) -> NoReturn:
        sys.stderr.write(SECRET)
        raise RuntimeError(SECRET)


class Unreportable(Fake):
    """Uses an error that only the parent may decide on."""

    def act(self) -> NoReturn:
        raise TokenlessError(ErrorCode.INVALID_CONFIG, SECRET, stage="extraction")


class Forged(Fake):
    """Replaces the answer, as a hijacked worker could."""

    def __init__(self, answer: bytes) -> None:
        self._answer = answer

    def act(self) -> None:
        vars(_worker)["encode_pages"] = lambda _: self._answer


class Launching(Fake):
    """Reports PDF_CORRUPT if the system refuses to start another process."""

    def act(self) -> None:
        try:
            subprocess.run([sys.executable, "-c", ""], check=True)
        except OSError as error:
            raise TokenlessError(ErrorCode.PDF_CORRUPT, "", stage="extraction") from error


class Filling(Fake):
    """Reports PDF_CORRUPT if the system refuses a file larger than any valid answer."""

    def __init__(self, target: Path) -> None:
        self._target = target

    def act(self) -> None:
        try:
            self._target.write_bytes(bytes(17 * 1024 * 1024))
        except OSError as error:
            raise TokenlessError(ErrorCode.PDF_CORRUPT, "", stage="extraction") from error


class CheckingLimits(Fake):
    """Fails unless every resource limit of Linux and macOS is a hard limit in this process."""

    def act(self) -> None:
        if sys.platform != "win32":
            import resource

            hard = {
                name: resource.getrlimit(getattr(resource, f"RLIMIT_{name}"))[1]
                for name in ("AS", "CPU", "FSIZE", "CORE", "NPROC")
            }
            if resource.RLIM_INFINITY in hard.values() or hard["CORE"] or hard["NPROC"]:
                raise RuntimeError
            if hard["CPU"] > 9:
                raise RuntimeError


class Meeting(Fake):
    """Returns only once all parties are inside their workers at the same time."""

    def __init__(self, barrier: Barrier) -> None:
        self._barrier = barrier

    def act(self) -> None:
        self._barrier.wait(timeout=60)


class CrashAfterMeeting(Meeting):
    def act(self) -> None:
        super().act()
        os.abort()
