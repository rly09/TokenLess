"""Pages as pictures and positioned text, made in a confined worker process."""

from tokenless_desktop.rendering.locate import PageText, Rect, find_text, locate_passage
from tokenless_desktop.rendering.renderer import PageRenderer

__all__ = ["PageRenderer", "PageText", "Rect", "find_text", "locate_passage"]
