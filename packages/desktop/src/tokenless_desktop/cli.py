"""`tokenless-desktop`: start the application.

Worker processes import this module when they start, so it loads the rest only when needed.
"""

from __future__ import annotations

import argparse
import logging
import multiprocessing
import signal
import sys
import webbrowser
from collections.abc import Sequence
from pathlib import Path


def main(arguments: Sequence[str] | None = None) -> int:
    multiprocessing.freeze_support()
    from tokenless_core import TokenlessError
    from tokenless_desktop import window
    from tokenless_desktop.application import build
    from tokenless_desktop.errors import AppError
    from tokenless_desktop.settings import DEFAULT_MODEL, AppSettings, default_home
    from tokenless_desktop.web.api import create_app
    from tokenless_desktop.web.server import LocalServer

    options = _parser().parse_args(arguments)
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    if options.verbose:
        logging.getLogger("tokenless").setLevel(logging.INFO)
    settings = AppSettings(
        home=options.data_dir or default_home(),
        embedding_model=None if options.keywords_only else DEFAULT_MODEL,
    )
    try:
        application = build(settings)
    except (TokenlessError, AppError) as error:
        sys.stderr.write(f"{error.code.value}: {error.message}\n")
        return 1
    try:
        server = LocalServer(create_app(application), options.port)
        server.start()
    except OSError:
        application.close()
        sys.stderr.write("The local service could not be started. Is the port in use?\n")
        return 1
    try:
        browser = options.browser or options.no_window or not window.is_available()
        if browser or not window.show(server.start_url):
            signal.signal(signal.SIGTERM, signal.default_int_handler)  # end as with Ctrl+C
            _serve(server.start_url, open_browser=not options.no_window)
            server.wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
        application.close()
    return 0


def _serve(url: str, *, open_browser: bool) -> None:
    sys.stdout.write(f"TokenLess is running. Its address for this session:\n{url}\n")
    sys.stdout.write("Keep it to yourself. Press Ctrl+C to stop.\n")
    sys.stdout.flush()
    if open_browser:
        webbrowser.open(url)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokenless-desktop", description="Local PDF library, reader, search and workspace"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="folder of the library and the models (default: $TOKENLESS_HOME or ~/.tokenless)",
    )
    parser.add_argument("--browser", action="store_true", help="use the browser, not a window")
    parser.add_argument(
        "--no-window", action="store_true", help="only start the service and print its address"
    )
    parser.add_argument("--port", type=int, default=0, help="port on 127.0.0.1 (default: free)")
    parser.add_argument(
        "--keywords-only", action="store_true", help="do not prepare search by meaning"
    )
    parser.add_argument("--verbose", action="store_true", help="log events, without content")
    return parser
