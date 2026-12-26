"""The process that the browser starts. It ends when the panel closes.

python -P -m tokenless_context.browser.host ORIGIN
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from typing import BinaryIO

from tokenless_context.browser import ORIGIN, wire
from tokenless_context.browser.requests import Requests
from tokenless_core import default_data_dir


def main(arguments: Sequence[str] | None = None) -> int:
    given = sys.argv[1:] if arguments is None else arguments
    # The browser has checked the registration already. This finds a registration for others.
    if not given or given[0] != ORIGIN:
        sys.stderr.write("TokenLess: only the TokenLess extension may start this program.\n")
        return 1
    # Standard output belongs to the protocol. Anything that prints goes to the log instead.
    with os.fdopen(os.dup(1), "wb") as output:
        os.dup2(2, 1)
        return serve(Requests(default_data_dir()), sys.stdin.buffer, output)


def serve(requests: Requests, source: BinaryIO, output: BinaryIO) -> int:
    try:
        while (body := wire.read(source)) is not None:
            wire.write(output, requests.answer(body))
    except (wire.BrokenConnection, BrokenPipeError):
        return 1
    except Exception as error:  # a traceback could show content of a pack
        sys.stderr.write(f"TokenLess: stopped by {type(error).__name__}.\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
