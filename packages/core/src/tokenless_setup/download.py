"""Download one public file, and keep it only if its SHA-256 is the expected one."""

from __future__ import annotations

import contextlib
import hashlib
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

import requests

from tokenless_core import ErrorCode, TokenlessError
from tokenless_core.assets import AssetFile

_BLOCK = 256 * 1024
_TIMEOUT = (15, 60)  # seconds to connect, and between two parts of the answer
_HEADERS = {"User-Agent": "model-fetch/1.0", "Accept-Encoding": "identity"}


def download(file: AssetFile, progress: Callable[[int], None] = lambda done: None) -> None:
    """The file appears under its name only when it is complete and verified."""
    host = urlsplit(file.url).hostname
    try:
        file.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(dir=file.path.parent, prefix=".download-")
    except OSError as error:
        raise _failed("The data folder cannot be written to.") from error
    partial = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            digest = hashlib.sha256()
            done = 0
            # `auth` keeps requests from sending a password that a .netrc file has for this host.
            with requests.get(
                file.url,
                headers=_HEADERS,
                auth=lambda request: request,
                timeout=_TIMEOUT,
                stream=True,
            ) as response:
                response.raise_for_status()
                for block in response.iter_content(_BLOCK):
                    done += len(block)
                    if done > file.size_bytes:
                        break
                    digest.update(block)
                    handle.write(block)
                    progress(done)
        if done != file.size_bytes or digest.hexdigest() != file.sha256:
            raise _failed(
                f"{file.name} from {host} is not the reviewed file: its size or SHA-256 differs. "
                "It was not saved."
            )
        partial.replace(file.path)
    except requests.RequestException as error:
        raise _failed(
            f"{file.name} could not be downloaded from {host} ({type(error).__name__}). "
            "Check the connection and try again."
        ) from error
    except OSError as error:
        raise _failed(f"{file.name} could not be saved. Check the free space.") from error
    finally:
        with contextlib.suppress(OSError):
            partial.unlink(missing_ok=True)


def _failed(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.DOWNLOAD_FAILED, message, stage="setup", retryable=True)
