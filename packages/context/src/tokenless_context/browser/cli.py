"""`tokenless browser`: connect the browser extension, check the connection, remove it."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tokenless_context.browser import EXTENSION_ID, registration
from tokenless_context.errors import PackError
from tokenless_core import default_data_dir


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    try:
        return int(options.run(options))
    except PackError as error:
        sys.stderr.write(f"{error.code.value}: {error.message}\n")
        return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokenless browser",
        description="Connect the TokenLess extension in Chrome and Brave to this installation",
    )
    commands = parser.add_subparsers(required=True, metavar="COMMAND")
    install = commands.add_parser("install", help="let the extension start TokenLess")
    install.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir(),
        help="folder of the packs (default: $TOKENLESS_HOME or ~/.tokenless)",
    )
    install.set_defaults(run=_install)
    status = commands.add_parser("status", help="start the registered program once and check it")
    status.set_defaults(run=_status)
    remove = commands.add_parser("uninstall", help="remove the connection; packs stay")
    remove.set_defaults(run=_uninstall)
    return parser


def _install(options: argparse.Namespace) -> int:
    made = registration.install(options.data_dir)
    version = registration.check(made)
    _say(f"Connected for Chrome and Brave: TokenLess {version}")
    _say(f"Registration: {made.manifest}")
    _say(f"Program: {made.program}")
    _say(f"The extension {EXTENSION_ID} can now read all packs in {options.data_dir}.")
    return 0


def _status(_: argparse.Namespace) -> int:
    found = registration.find()
    if found is None:
        _say("Not connected. Connect it with: tokenless browser install")
        return 1
    _say(f"Connected: TokenLess {registration.check(found)}")
    _say(f"Registration: {found.manifest}")
    _say(f"Program: {found.program}")
    return 0


def _uninstall(_: argparse.Namespace) -> int:
    if registration.uninstall():
        _say("The connection was removed. Your packs were not changed.")
    else:
        _say("There was no connection.")
    return 0


def _say(text: str) -> None:
    sys.stdout.write(text + "\n")
