"""Check an installed tokenless-desktop: start it, import a PDF, search and draw a page."""

from __future__ import annotations

import http.client
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

FIXTURE = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "phase0" / "mixed_scanned.pdf"
)


def main() -> None:
    program = shutil.which("pannier-desktop")
    if program is None:
        raise SystemExit("The command pannier-desktop is not installed")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        process = subprocess.Popen(  # noqa: S603 - our own program
            [program, "--no-window", "--data-dir", folder], stdout=subprocess.PIPE, text=True
        )
        try:
            _use(_address(process))
        finally:
            process.terminate()
            process.communicate(timeout=30)
    print("OK: the installed application imports, searches and draws")


def _address(process: subprocess.Popen[str]) -> str:
    if process.stdout is None:
        raise SystemExit("No output")
    process.stdout.readline()  # the sentence before the address
    return process.stdout.readline().strip()


def _use(start_url: str) -> None:
    port = int(start_url.split(":")[2].split("/")[0])
    cookie = _request(port, "GET", start_url.split(str(port), 1)[1], {}, None, 303)[0]
    headers = {"cookie": cookie.split(";")[0]}
    styles = ("/tokens.css", "/controls.css", "/app.css", "/fonts/anek-latin.woff2")
    for name in ("/", "/app.js", *styles, "/pannier.svg", "/favicon.ico"):
        _request(port, "GET", name, headers)
    named = {**headers, "x-file-name": "smoke.pdf"}
    made = _request(port, "POST", "/api/documents", named, FIXTURE.read_bytes(), 201)[1]
    key = json.loads(made)["document"]["id"]
    deadline = time.monotonic() + 60
    while (state := _document(port, headers))["state"] not in ("ready", "failed"):
        if time.monotonic() > deadline:
            raise SystemExit("The document was not indexed in time")
        time.sleep(0.2)
    if state["state"] != "ready" or state["pages_without_text"] != [2]:
        raise SystemExit(f"Unexpected result: {state['state']}, {state['error_code']}")
    _request(port, "POST", "/api/search", headers, b'{"query": "the"}')
    picture = _request(port, "GET", f"/api/documents/{key}/pages/1/image?width=800", headers)[1]
    if not picture.startswith(b"\x89PNG"):
        raise SystemExit("The page was not drawn")


def _document(port: int, headers: dict[str, str]) -> dict[str, Any]:
    state = json.loads(_request(port, "GET", "/api/state", headers)[1])
    found: dict[str, Any] = state["documents"][0]
    return found


def _request(
    port: int,
    method: str,
    path: str,
    headers: dict[str, str],
    body: bytes | None = None,
    expected: int = 200,
) -> tuple[str, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        connection.request(method, path, body, headers)
        reply = connection.getresponse()
        content = reply.read()
        if reply.status != expected:
            raise SystemExit(f"{method} {path.split('?')[0]}: status {reply.status}")
        return reply.getheader("set-cookie") or "", content
    finally:
        connection.close()


if __name__ == "__main__":
    main()
