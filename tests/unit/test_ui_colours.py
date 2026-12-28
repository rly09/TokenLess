"""The design system in brand/: one set of colours for every interface, with enough contrast."""

from __future__ import annotations

import re

import pytest

from helpers import REPO_ROOT

TOKENS = REPO_ROOT / "brand/tokens.css"
STYLES = (
    REPO_ROOT / "brand/controls.css",
    REPO_ROOT / "packages/desktop/src/tokenless_desktop/ui/app.css",
    REPO_ROOT / "apps/extension/static/panel.css",
)
TEXT = 4.5
SHAPE = 3.0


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


THEMES = _themes(TOKENS.read_text(encoding="utf-8"))


def test_both_ways_to_choose_dark_have_the_same_colours() -> None:
    light, dark, chosen_dark = THEMES
    assert dark == chosen_dark
    assert light != dark
    assert light.keys() == dark.keys()


def test_the_bag_and_the_frame_are_the_same_in_every_theme() -> None:
    light, dark, _ = THEMES
    for name in ("bag", "on-bag", "frame", "on-frame"):
        assert light[name] == dark[name]


@pytest.mark.parametrize("path", STYLES, ids=lambda path: path.name)
def test_no_interface_has_colours_of_its_own(path: object) -> None:
    css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)  # type: ignore[attr-defined]
    # The pages of a PDF are white paper in both themes. Nothing else is outside of the tokens.
    assert set(re.findall(r"#[0-9a-f]{3,8}\b", css)) <= {"#fff"}


@pytest.mark.parametrize("theme", THEMES[:2], ids=["light", "dark"])
def test_contrast(theme: dict[str, str]) -> None:
    pairs = [
        (ink, ground)
        for ink in ("ink", "ink-2", "ink-3")
        for ground in ("desk", "ground", "panel", "raised", "hover", "active")
    ]
    pairs += [("ink", "bag-soft"), ("ink-2", "bag-soft"), ("on-bag", "bag"), ("on-bag", "bag-2")]
    pairs += [("on-frame", "frame"), ("on-frame-2", "frame"), ("on-frame", "frame-2")]
    pairs += [("on-solid", "solid"), ("on-solid", "solid-2"), ("ink", "reflector-soft")]
    pairs += [("reflector", ground) for ground in ("ground", "raised", "hover", "reflector-soft")]
    weak = {pair: _contrast(theme[pair[0]], theme[pair[1]]) for pair in pairs}
    assert {pair: ratio for pair, ratio in weak.items() if ratio < TEXT} == {}
    shapes = [(line, ground) for line in ("edge", "bag-line") for ground in ("ground", "raised")]
    weak = {pair: _contrast(theme[pair[0]], theme[pair[1]]) for pair in shapes}
    assert {pair: ratio for pair, ratio in weak.items() if ratio < SHAPE} == {}
