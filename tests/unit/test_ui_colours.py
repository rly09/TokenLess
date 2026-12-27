"""The colours of the desktop application and the side panel: the same, with enough contrast."""

from __future__ import annotations

import re

import pytest

from helpers import REPO_ROOT

DESKTOP = REPO_ROOT / "packages/desktop/src/tokenless_desktop/ui/app.css"
PANEL = REPO_ROOT / "apps/extension/static/panel.css"
TEXT = 4.5
FIELD = 3.0


def _themes(css: str) -> list[dict[str, str]]:
    """The colours of each block that sets them: light first, then dark."""
    blocks = re.findall(r"\{([^{}]*--ground:[^{}]*)\}", css)
    return [dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]{6})", block)) for block in blocks]


def _luminance(colour: str) -> float:
    parts = [int(colour[at : at + 2], 16) / 255 for at in (1, 3, 5)]
    red, green, blue = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in parts)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(one: str, other: str) -> float:
    dark, light = sorted((_luminance(one), _luminance(other)))
    return (light + 0.05) / (dark + 0.05)


THEMES = _themes(DESKTOP.read_text(encoding="utf-8"))


def test_both_ways_to_choose_dark_have_the_same_colours() -> None:
    light, dark, chosen_dark = THEMES
    assert dark == chosen_dark
    assert light != dark


def test_the_side_panel_has_the_colours_of_the_application() -> None:
    panel = _themes(PANEL.read_text(encoding="utf-8"))
    assert len(panel) == 2
    for ours, theirs in zip(THEMES, panel, strict=False):
        assert theirs.items() <= ours.items()


@pytest.mark.parametrize("theme", THEMES[:2], ids=["light", "dark"])
def test_contrast(theme: dict[str, str]) -> None:
    grounds = ("ground", "panel", "raised", "hover")
    for ground in grounds:
        for ink in ("ink", "ink-2", "ink-3"):
            assert _contrast(theme[ink], theme[ground]) >= TEXT, (ink, ground)
    # On a chosen row the weakest ink is replaced by the second one.
    assert _contrast(theme["ink-2"], theme["active"]) >= TEXT
    assert _contrast(theme["on-solid"], theme["solid"]) >= TEXT
    for ground in ("ground", "raised"):
        assert _contrast(theme["edge"], theme[ground]) >= FIELD
