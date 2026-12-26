"""Tells Chrome and Brave which program to start. Two small files, both for this user only.

Brave looks into the folder of Chrome (tried on 2026-12-25), so one registration is for both.
Only macOS: no other system was tried.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from tokenless_context.browser import HOST_NAME, ORIGIN, PROTOCOL
from tokenless_context.errors import PackError, PackErrorCode

LAUNCHER = "browser-host"
_MARK = "# Written by: tokenless browser install"
_SECONDS = 20


@dataclass(frozen=True, slots=True)
class Registration:
    manifest: Path
    program: Path


def install(data_dir: Path) -> Registration:
    manifest = _manifest_path()
    folder = data_dir.expanduser().absolute()
    program = folder / LAUNCHER
    # The browser does not know the variables of a terminal, so the folder is written down. -P:
    # Python does not import from the folder in which the browser happens to be.
    lines = (
        "#!/bin/sh",
        _MARK,
        f"TOKENLESS_HOME={shlex.quote(str(folder))}",
        "export TOKENLESS_HOME",
        f'exec {shlex.quote(sys.executable)} -P -m tokenless_context.browser.host "$@"',
    )
    content = {
        "name": HOST_NAME,
        "description": "TokenLess: context packs on this computer",
        "path": str(program),
        "type": "stdio",
        "allowed_origins": [ORIGIN],
    }
    try:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        _replace(program, "\n".join(lines) + "\n", 0o700)
        manifest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        _replace(manifest, json.dumps(content, indent=2) + "\n", 0o600)
    except OSError as error:
        raise _failed("The connection could not be registered.") from error
    return Registration(manifest, program)


def find() -> Registration | None:
    manifest = _manifest_path()
    try:
        content = json.loads(manifest.read_bytes())
        return Registration(manifest, Path(content["path"]))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise _failed(
            "The registration is damaged. Repair it with: tokenless browser install"
        ) from error


def uninstall() -> bool:
    """Removes both files, and nothing that TokenLess did not write."""
    try:
        found = find()
    except PackError:
        found = Registration(_manifest_path(), Path())
    if found is None:
        return False
    try:
        if found.program.is_file() and _MARK in found.program.read_text("utf-8", "replace"):
            found.program.unlink()
        found.manifest.unlink()
    except OSError as error:
        raise _failed("The registration could not be removed.") from error
    return True


def check(found: Registration) -> str:
    """Starts the program as the browser would, and returns its version."""
    request = {"v": PROTOCOL, "id": 1, "method": "hello", "params": {}}
    body = json.dumps(request).encode()
    try:
        done = subprocess.run(  # noqa: S603 - the program that was registered
            [found.program, ORIGIN],
            input=len(body).to_bytes(4, sys.byteorder) + body,
            capture_output=True,
            check=False,
            timeout=_SECONDS,
        )
        return str(json.loads(done.stdout[4:])["result"]["version"])
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        raise _failed(
            "The registered program does not answer. Repair it with: tokenless browser install"
        ) from error


def _manifest_path() -> Path:
    if sys.platform != "darwin":
        raise _failed("The browser extension can be connected on macOS only so far.")
    library = Path.home() / "Library" / "Application Support"
    return library / "Google" / "Chrome" / "NativeMessagingHosts" / f"{HOST_NAME}.json"


def _replace(path: Path, text: str, mode: int) -> None:
    """At once, so that the browser never reads half of a file. A link is replaced, not followed."""
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
        Path(name).chmod(mode)
        Path(name).replace(path)
    except OSError:
        Path(name).unlink(missing_ok=True)
        raise


def _failed(message: str) -> PackError:
    return PackError(PackErrorCode.BROWSER_UNAVAILABLE, message)
