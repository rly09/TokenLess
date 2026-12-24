"""One running application for each data folder. The system frees the lock if the process ends."""

from __future__ import annotations

import errno
import os
import sys
from pathlib import Path

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

_TAKEN = {errno.EACCES, errno.EAGAIN, errno.EDEADLK}
_PLACE = 1 << 30  # Windows locks bytes against reading, so use one far behind the empty file


class FolderLock:
    def __init__(self, path: Path) -> None:
        """Raises BlockingIOError if another process has the lock, else OSError on a failure."""
        self._handle: int | None = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            if sys.platform == "win32":
                os.lseek(self._handle, _PLACE, os.SEEK_SET)
                msvcrt.locking(self._handle, msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(self._handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            os.close(self._handle)
            self._handle = None
            if error.errno in _TAKEN:
                raise BlockingIOError(error.errno, "the folder is in use") from error
            raise

    def release(self) -> None:
        if self._handle is not None:
            os.close(self._handle)  # this also ends the lock
            self._handle = None
