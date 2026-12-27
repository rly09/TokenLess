"""The logo files are what scripts/build_brand.py draws, and the interfaces use them."""

from __future__ import annotations

import importlib.util
import json
import re
import struct
import sys
import zlib
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
EXTENSION = REPO_ROOT / "apps" / "extension"


@pytest.fixture(scope="module")
def brand() -> ModuleType:
    path = REPO_ROOT / "scripts" / "build_brand.py"
    spec = importlib.util.spec_from_file_location("build_brand", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


def _pixels(png: bytes) -> bytes:
    """Compared instead of the file, because versions of zlib compress differently."""
    start = png.index(b"IDAT")
    length = struct.unpack(">I", png[start - 4 : start])[0]
    return zlib.decompress(png[start + 4 : start + 4 + length])


def test_the_files_are_up_to_date(brand: ModuleType) -> None:
    for path, text in brand.texts().items():
        assert path.read_text(encoding="utf-8") == text, path
    for path, data in brand.pictures().items():
        found = path.read_bytes()
        if path.suffix == ".png":
            assert _pixels(found) == _pixels(data), path
        else:
            assert found == data, path


@pytest.mark.parametrize("size", [16, 32, 48, 128, 512])
def test_the_mark_is_sharp_in_every_icon(brand: ModuleType, size: int) -> None:
    tile = next(tile for tile in brand.ICONS if tile.size == size)
    row_length = 1 + 4 * size
    rows = brand.pixels(tile)
    colors = set()
    for left, top, width, height in tile.mark():
        for y in range(top, top + height):
            row = rows[y * row_length + 1 : (y + 1) * row_length]
            colors |= {row[4 * x : 4 * x + 4] for x in range(left, left + width)}
    assert colors == {b"\xff\xff\xff\xff"}
    area = sum(width * height for _, _, width, height in tile.mark())
    assert rows.count(b"\xff" * 4) <= area  # and there is no white elsewhere


def test_the_interfaces_show_the_logo_in_its_own_size(brand: ModuleType) -> None:
    width = f"{brand.lockup(brand.COMPACT)[1]:g}"
    panel = (EXTENSION / "static" / "panel.html").read_text(encoding="utf-8")
    script = (brand.DESKTOP / "ui" / "dom.js").read_text(encoding="utf-8")
    assert f'<svg width="{width}" height="16"' in panel
    assert f'brand("logo", {width}, 16' in script


def test_the_extension_is_built_with_the_icons_of_its_manifest(brand: ModuleType) -> None:
    manifest = json.loads((EXTENSION / "static" / "manifest.json").read_text(encoding="utf-8"))
    sizes = re.search(r"\[([\d, ]+)\]\.map", (EXTENSION / "build.mjs").read_text(encoding="utf-8"))
    assert sizes is not None
    copied = {f"icon-{size.strip()}.png" for size in sizes[1].split(",")}
    icons = {**manifest["icons"], **manifest["action"]["default_icon"]}
    assert set(icons.values()) <= copied
    assert all((brand.BRAND / name).is_file() for name in copied)
