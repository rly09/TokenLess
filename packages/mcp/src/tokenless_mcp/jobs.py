"""Bounded background work that outlives the call that asked for it.

Clients give up on a call after a minute or so. The work goes on, and a repeated call joins it
instead of starting it again.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Awaitable, Callable, Hashable
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import TypeVar

from tokenless_mcp.errors import ServerError, ServerErrorCode

_T = TypeVar("_T")
_REPORT_SECONDS = 1.0

Report = Callable[[float, str], Awaitable[None]]


class Progress:
    """Passed to the work. `step` also ends work that is no longer wanted."""

    def __init__(self, stopping: threading.Event) -> None:
        self._stopping = stopping
        self.message = "Waiting for a free worker"

    def step(self, message: str) -> None:
        if self._stopping.is_set():
            raise ServerError(ServerErrorCode.SERVER_STOPPING, "The server is stopping.")
        self.message = message


class JobPool:
    def __init__(self, name: str, workers: int, max_waiting: int) -> None:
        self._executor = ThreadPoolExecutor(workers, thread_name_prefix=name)
        self._limit = workers + max_waiting
        self._stopping = threading.Event()
        self._lock = threading.Lock()
        self._jobs: dict[Hashable, tuple[Future[object], Progress]] = {}

    async def run(
        self, key: Hashable, work: Callable[[Progress], _T], report: Report | None = None
    ) -> _T:
        """Wait for the work with this key, and start it if it is not running.

        The same key must always mean the same work. If the caller is cancelled, the work goes on.
        """
        future, progress = self._start(key, work)
        waiting = asyncio.wrap_future(future)
        waiting.add_done_callback(_retrieve)
        started = time.monotonic()
        while True:
            done, _ = await asyncio.wait({waiting}, timeout=_REPORT_SECONDS)
            if done:
                return waiting.result()  # type: ignore[return-value] # the key names the work
            if report is not None:
                await report(time.monotonic() - started, progress.message)

    def close(self, grace_seconds: float) -> bool:
        """Refuse new work and drop what waits. Returns whether running work has ended."""
        self._stopping.set()
        self._executor.shutdown(wait=False, cancel_futures=True)
        with self._lock:
            running = [future for future, _ in self._jobs.values()]
        return not wait(running, timeout=grace_seconds).not_done

    def _start(
        self, key: Hashable, work: Callable[[Progress], object]
    ) -> tuple[Future[object], Progress]:
        with self._lock:
            found = self._jobs.get(key)
            if found is not None:
                return found
            if self._stopping.is_set():
                raise ServerError(ServerErrorCode.SERVER_STOPPING, "The server is stopping.")
            if len(self._jobs) >= self._limit:
                raise ServerError(
                    ServerErrorCode.SERVER_BUSY,
                    "Too many requests are waiting. Try again when some have finished.",
                )
            progress = Progress(self._stopping)
            future = self._executor.submit(work, progress)
            self._jobs[key] = (future, progress)
        future.add_done_callback(lambda _: self._forget(key))
        return future, progress

    def _forget(self, key: Hashable) -> None:
        with self._lock:
            self._jobs.pop(key, None)


def _retrieve(future: asyncio.Future[object]) -> None:
    """Mark an exception as seen. Otherwise asyncio logs it if the caller has given up."""
    if not future.cancelled():
        future.exception()
