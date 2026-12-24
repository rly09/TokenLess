"""Background work in daemon threads, so that quitting never waits for a long document."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from concurrent.futures import CancelledError

from tokenless_core.integration import log_event


class WorkQueue:
    """Runs jobs in order. A job with a key that is already waiting is not added again."""

    def __init__(self, name: str, workers: int) -> None:
        self._jobs: queue.Queue[tuple[str, Callable[[], None]]] = queue.Queue()
        self._waiting: set[str] = set()
        self._lock = threading.Lock()
        self._stopping = threading.Event()
        for number in range(workers):
            threading.Thread(target=self._run, name=f"{name}-{number}", daemon=True).start()

    def submit(self, key: str, job: Callable[[], None]) -> None:
        with self._lock:
            if key in self._waiting or self._stopping.is_set():
                return
            self._waiting.add(key)
        self._jobs.put((key, job))

    def check(self) -> None:
        """Called by jobs between steps. Ends them when the application stops."""
        if self._stopping.is_set():
            raise CancelledError

    def stop(self) -> None:
        self._stopping.set()

    def _run(self) -> None:
        while True:
            key, job = self._jobs.get()
            with self._lock:
                self._waiting.discard(key)
            if self._stopping.is_set():
                return
            try:
                job()
            except CancelledError:
                pass
            except Exception as error:  # the thread must survive; the text could have content
                log_event("job_failed", code=type(error).__name__)
