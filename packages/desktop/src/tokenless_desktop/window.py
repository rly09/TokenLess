"""The native window: the web view of the operating system, through pywebview (optional)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_UI = Path(__file__).resolve().parent / "ui"


def is_available() -> bool:
    return importlib.util.find_spec("webview") is not None


def show(url: str) -> bool:
    """Blocks until the window is closed. Must run in the main thread.

    Returns False if the system has no web view, for example Linux without GTK or Qt.
    """
    import webview
    from webview.errors import WebViewException

    webview.settings["ALLOW_DOWNLOADS"] = False
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False
    webview.create_window(
        "TokenLess",
        url,
        width=1320,
        height=860,
        min_size=(860, 560),
        text_select=True,
        background_color="#101010",
    )
    try:
        webview.start(
            private_mode=True,  # nothing of the interface is stored by the web view
            icon=str(_UI / ("favicon.ico" if sys.platform == "win32" else "icon.png")),
        )
    except WebViewException:
        return False
    return True
