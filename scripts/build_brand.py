"""Draw the TokenLess identity, and write every file that shows it (brand/README.md).

    python scripts/build_brand.py

The geometry below is the only source. No font is used, so no font license applies, and nothing
but the standard library is needed. The colours are those of the interfaces.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BRAND = REPO_ROOT / "brand"
DESKTOP = REPO_ROOT / "packages" / "desktop" / "src" / "tokenless_desktop"

INK = "#141414"  # --ink on light grounds, and the ground of the icon
PAPER = "#ededed"  # --ink on dark grounds
WHITE = "#ffffff"  # --on-solid: the mark on the icon

Point = tuple[float, float]
Rectangle = tuple[int, int, int, int]  # x, y, width, height
Corner = tuple[Point, Point, Point]  # where it begins, its sharp point, where it ends

# A T and an L fill a square of three by three cells and leave one cell out. Lines are 2 units and
# gaps 1 unit wide, so the mark is sharp at every multiple of 8 pixels.
UNITS = 8
MARK: tuple[Rectangle, ...] = ((0, 0, 8, 2), (3, 2, 2, 3), (0, 3, 2, 5), (2, 6, 6, 2))
T = ((0, 0), (8, 0), (8, 2), (5, 2), (5, 5), (3, 5), (3, 2), (0, 2))
L = ((0, 3), (2, 3), (2, 6), (8, 6), (8, 8), (0, 8))


@dataclass(frozen=True)
class Cut:
    """The proportions of the letters, in the units of a lockup whose mark is 16 high."""

    cap: float
    x_height: float
    upright: float  # thickness of upright lines
    level: float  # thickness of level lines, thinner because they look heavier
    space: float  # between two upright lines of different letters
    gap: float  # between the mark and the wordmark


PRIMARY = Cut(cap=12, x_height=8.8, upright=2, level=1.7, space=1.9, gap=7)
COMPACT = Cut(cap=10, x_height=7.5, upright=1.85, level=1.6, space=2, gap=7)  # below 24 px
ROUND = 0.6  # how full a corner is. A circle has 0.55


def mark_path(scale: float = 1, x: float = 0, y: float = 0) -> str:
    return "".join(_polygon([(x + a * scale, y + b * scale) for a, b in shape]) for shape in (T, L))


def _number(value: float) -> str:
    return f"{round(value, 2) + 0:g}"


def _polygon(points: list[Point]) -> str:
    return "M" + "L".join(f"{_number(x)} {_number(y)}" for x, y in points) + "z"


class Wordmark:
    """Draws letters from left to right. Heights are measured from the baseline."""

    def __init__(self, cut: Cut, x: float, baseline: float) -> None:
        self.cut = cut
        self.x = x
        self.baseline = baseline
        self.path = ""

    def draw(self) -> str:
        self._capital_t()
        self.x -= 0.75 * self.cut.space  # the o moves under the arm of the T
        self._o()
        self._k()
        self._e()
        self._n()
        self._capital_l()
        self._e()
        self._s()
        self._s()
        return self.path

    # The letters. `self.x` is the left edge.

    def _capital_t(self) -> None:
        cut = self.cut
        width = 0.76 * cut.cap
        self._box(0, cut.cap - cut.level, width, cut.level)
        self._box((width - cut.upright) / 2, 0, cut.upright, cut.cap - cut.level)
        self._advance(width, 0.55)

    def _capital_l(self) -> None:
        cut = self.cut
        width = 0.6 * cut.cap
        self._box(0, 0, cut.upright, cut.cap)
        self._box(cut.upright, 0, width - cut.upright, cut.level)
        self._advance(width, 0.5)

    def _o(self) -> None:
        width = 0.98 * self.cut.x_height
        left, right, bottom, top = self._frame(width)
        corners = [(left, bottom), (right, bottom), (right, top), (left, top)]
        self._stroke(corners, [self._radius()] * 4, closed=True)
        self._advance(width, 0.85)

    def _e(self) -> None:
        width = 0.94 * self.cut.x_height
        left, right, bottom, top = self._frame(width)
        middle = 0.49 * self.cut.x_height
        radius = self._radius()
        line = [(left, middle), (right, middle), (right, top), (left, top), (left, bottom)]
        end = width - 0.08 * self.cut.x_height
        self._stroke([*line, (end, bottom)], [0, 0, radius, radius, radius, 0])
        self._advance(width, 0.75)

    def _n(self) -> None:
        width = 0.88 * self.cut.x_height
        left, right, _, top = self._frame(width)
        self._box(0, 0, self.cut.upright, self.cut.x_height)
        self._stroke([(left, top), (right, top), (right, 0)], [0, self._radius(), 0])
        self._advance(width, 1)

    def _s(self) -> None:
        width = 0.8 * self.cut.x_height
        left, right, bottom, top = self._frame(width)
        middle = 0.51 * self.cut.x_height
        upper, lower = (top - middle) / 2, (middle - bottom) / 2
        inset = 0.09 * self.cut.x_height
        line = [(width - inset, top), (left, top), (left, middle), (right, middle)]
        line += [(right, bottom), (inset / 2, bottom)]
        self._stroke(line, [0, upper, upper, lower, lower, 0])
        self._advance(width, 0.75)

    def _k(self) -> None:
        cut = self.cut
        width, foot = 0.92 * cut.x_height, 0.96 * cut.x_height
        wide = 1.2 * cut.upright  # a level section of a slanted line
        self._box(0, 0, cut.upright, cut.cap)
        low = 0.5 * cut.x_height  # where the arm leaves the stem
        slope = (cut.x_height - low) / (width - wide - cut.upright)

        def under_arm(x: float) -> float:
            return cut.x_height - slope * (width - x)

        arm = [(cut.upright, low), (width - wide, cut.x_height), (width, cut.x_height)]
        self._shape([*arm, (cut.upright, under_arm(cut.upright))])
        # The leg leaves the arm, and begins a little inside it.
        start = cut.upright + 0.15 * cut.x_height
        fall = under_arm(start) / (foot - wide - start)
        end = (fall * foot - cut.x_height + slope * width) / (slope + fall)
        inside = 0.3 * cut.upright
        leg = [(foot - wide, 0), (start, under_arm(start)), (start, under_arm(start) + inside)]
        self._shape([*leg, (end, under_arm(end)), (foot, 0)])
        self._advance(foot, 0.35)

    # Tools

    def _advance(self, width: float, space: float) -> None:
        self.x += width + space * self.cut.space

    def _radius(self) -> float:
        return 0.46 * self.cut.x_height - self.cut.upright / 2

    def _frame(self, width: float) -> tuple[float, float, float, float]:
        """The middle of the lines at the left, right, bottom and top of a small letter."""
        upright, level = self.cut.upright / 2, self.cut.level / 2
        return upright, width - upright, level, self.cut.x_height - level

    def _place(self, point: Point) -> Point:
        return self.x + point[0], self.baseline - point[1]

    def _shape(self, points: list[Point]) -> None:
        """Always drawn in the same direction, so that shapes that overlap do not cut holes."""
        turns = zip(points, [*points[1:], points[0]], strict=True)
        area = sum(ax * by - bx * ay for (ax, ay), (bx, by) in turns)
        self.path += _polygon([self._place(p) for p in (points if area > 0 else points[::-1])])

    def _box(self, x: float, y: float, width: float, height: float) -> None:
        right, top = x + width, y + height
        self._shape([(x, y), (right, y), (right, top), (x, top)])

    def _stroke(self, line: list[Point], radii: list[float], *, closed: bool = False) -> None:
        """The outline of a line that turns at right angles only."""
        near, far = (self._edge(line, radii, side, closed) for side in (-1, 1))
        back = [(end, point, begin) for begin, point, end in reversed(far)]
        if closed:
            self.path += self._curve(near) + "z" + self._curve(back) + "z"
        else:
            self.path += self._curve(near + back) + "z"

    def _edge(self, line: list[Point], radii: list[float], side: int, closed: bool) -> list[Corner]:
        ways = []
        for (ax, ay), (bx, by) in zip(line, [*line[1:], line[0]], strict=True):
            length = abs(bx - ax) + abs(by - ay)
            ways.append(((bx - ax) / length, (by - ay) / length))
        corners: list[Corner] = []
        for index, (x, y) in enumerate(line):
            old, new = ways[index - 1], ways[index]
            if not closed and index in (0, len(line) - 1):
                way = new if index == 0 else old
                point = x - way[1] * self._half(way) * side, y + way[0] * self._half(way) * side
                corners.append((point, point, point))
                continue
            a, b = self._half(old), self._half(new)
            point = (x - (old[1] * a + new[1] * b) * side, y + (old[0] * a + new[0] * b) * side)
            inner = (old[0] * new[1] - old[1] * new[0]) * side  # 1 on the inner edge, or -1
            radius = radii[index]
            before = max(0.0, radius - inner * b) if radius else 0.0
            after = max(0.0, radius - inner * a) if radius else 0.0
            begin = point[0] - old[0] * before, point[1] - old[1] * before
            end = point[0] + new[0] * after, point[1] + new[1] * after
            corners.append((begin, point, end))
        return corners

    def _half(self, way: Point) -> float:
        return (self.cut.upright if way[0] == 0 else self.cut.level) / 2

    def _curve(self, corners: list[Corner]) -> str:
        path = ""
        for begin, point, end in corners:
            x, y = self._place(begin)
            path += f"{'L' if path else 'M'}{_number(x)} {_number(y)}"
            if begin == end:
                continue
            handles = [
                (side[0] + (point[0] - side[0]) * ROUND, side[1] + (point[1] - side[1]) * ROUND)
                for side in (begin, end)
            ]
            numbers = [_number(v) for p in (*handles, end) for v in self._place(p)]
            path += "C" + " ".join(numbers)
        return path


def lockup(cut: Cut) -> tuple[str, float]:
    """The mark and the word, 16 units high, and the width."""
    word = Wordmark(cut, 16 + cut.gap, 8 + cut.cap / 2)
    path = mark_path(2) + word.draw()
    return path, round(word.x - 0.75 * cut.space + 0.005, 2)


# SVG


def svg(path: str, width: float, height: float, color: str, title: str = "TokenLess") -> str:
    size = f'width="{_number(width)}" height="{_number(height)}"'
    box = f'viewBox="0 0 {_number(width)} {_number(height)}"'
    head = f'<svg xmlns="http://www.w3.org/2000/svg" {size} {box} role="img" aria-label="{title}">'
    return f'{head}\n<path fill="{color}" d="{path}"/>\n</svg>\n'


def sprite() -> str:
    """What the interfaces show with <use>. It takes the colour of the text around it."""
    compact, width = lockup(COMPACT)
    parts = [
        ("mark", f"0 0 {UNITS} {UNITS}", mark_path()),
        ("logo", f"0 0 {_number(width)} 16", compact),
    ]
    symbols = "".join(
        f'<symbol id="{name}" viewBox="{box}"><path fill="currentColor" d="{path}"/></symbol>\n'
        for name, box, path in parts
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg">\n{symbols}</svg>\n'


# The icon: the mark on a tile, so that it is visible on light and on dark toolbars


@dataclass(frozen=True)
class Tile:
    """All values are whole pixels, so that no line of the mark is blurred."""

    size: int
    line: int
    gap: int
    margin: int = 0  # transparent, around the tile

    def mark(self) -> list[Rectangle]:
        """`MARK` with its own thickness of line and gap. Sizes below 32 need a larger share."""
        step = self.line + self.gap
        whole = 3 * self.line + 2 * self.gap
        left = (self.size - whole + 1) // 2  # an odd pixel goes to the side without the notch
        top = (self.size - whole) // 2

        def at(units: int) -> int:
            return units // 3 * step + units % 3 * self.line // 2

        return [
            (left + at(x), top + at(y), at(x + w) - at(x), at(y + h) - at(y)) for x, y, w, h in MARK
        ]


ICONS = (Tile(16, 3, 1), Tile(32, 6, 3), Tile(48, 8, 4), Tile(128, 20, 10), Tile(512, 80, 40))
# With the free border that macOS expects around the icon of a program.
APPLICATION = Tile(1024, 128, 64, margin=100)
FAVICON = ICONS[:3]
CORNER = 7 / 32  # radius of the tile, as a share of its width


def icon_svg() -> str:
    tile = f'<rect width="128" height="128" rx="28" fill="{INK}"/>'
    head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
    return f'{head}\n{tile}\n<path fill="{WHITE}" d="{mark_path(10, 24, 24)}"/>\n</svg>\n'


def pixels(tile: Tile) -> bytes:
    """Rows of a PNG: a byte for the filter, then red, green, blue and alpha of each pixel."""
    size, first, last = tile.size, tile.margin, tile.size - tile.margin
    radius = (last - first) * CORNER
    ink, white = (bytes.fromhex(color[1:]) for color in (INK, WHITE))
    steps = 16
    rows = []
    for y in range(size):
        # How much of each pixel at the left end of this row the tile covers. The right is the same.
        cover = [0.0] * (int(radius) + 1)
        for step in range(steps):
            height = y + (step + 0.5) / steps
            if not first < height < last:
                continue
            away = max(0.0, radius - min(height - first, last - height))
            inset = radius - (radius**2 - away**2) ** 0.5
            for x in range(len(cover)):
                cover[x] += min(1.0, max(0.0, x + 1 - inset)) / steps
        edge = [ink + bytes([round(255 * value)]) for value in cover]
        middle = [ink + bytes([255 if first <= y < last else 0])] * (last - first - 2 * len(edge))
        nothing = [ink + b"\0"] * first
        row = [*nothing, *edge, *middle, *reversed(edge), *nothing]
        for left, top, width, tall in tile.mark():
            if top <= y < top + tall:
                row[left : left + width] = [white + b"\xff"] * width
        rows.append(b"\0" + b"".join(row))
    return b"".join(rows)


def png(tile: Tile) -> bytes:
    def chunk(name: bytes, data: bytes) -> bytes:
        check = zlib.crc32(name + data)
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", check)

    header = struct.pack(">IIBBBBB", tile.size, tile.size, 8, 6, 0, 0, 0)
    body = zlib.compress(pixels(tile), 9)
    signature = b"\x89PNG\r\n\x1a\n"
    return signature + chunk(b"IHDR", header) + chunk(b"IDAT", body) + chunk(b"IEND", b"")


def ico(tiles: tuple[Tile, ...]) -> bytes:
    """With uncompressed pictures, which every version of Windows reads."""
    pictures = [_bitmap(tile) for tile in tiles]
    head = struct.pack("<HHH", 0, 1, len(tiles))
    offset = len(head) + 16 * len(tiles)
    for tile, picture in zip(tiles, pictures, strict=True):
        head += struct.pack("<BBBBHHII", tile.size, tile.size, 0, 0, 1, 32, len(picture), offset)
        offset += len(picture)
    return head + b"".join(pictures)


def _bitmap(tile: Tile) -> bytes:
    size, data = tile.size, pixels(tile)
    length = 1 + 4 * size
    rows = [data[start + 1 : start + length] for start in range(0, len(data), length)]
    body = b"".join(
        bytes((row[at + 2], row[at + 1], row[at], row[at + 3]))
        for row in reversed(rows)
        for at in range(0, len(row), 4)
    )
    mask = bytes((size + 31) // 32 * 4 * size)  # unused, because the pixels have an alpha value
    # The height counts the picture and the mask.
    return struct.pack("<IiiHHIIiiII", 40, size, 2 * size, 1, 32, 0, 0, 0, 0, 0, 0) + body + mask


# Files


def texts() -> dict[Path, str]:
    logo, width = lockup(PRIMARY)
    compact, narrow = lockup(COMPACT)
    files = {BRAND / "tokenless.svg": sprite(), BRAND / "icon.svg": icon_svg()}
    for ground, color in (("light", INK), ("dark", PAPER)):
        files[BRAND / f"logo-on-{ground}.svg"] = svg(logo, width, 16, color)
        files[BRAND / f"logo-compact-on-{ground}.svg"] = svg(compact, narrow, 16, color)
        files[BRAND / f"mark-on-{ground}.svg"] = svg(mark_path(2), 16, 16, color)
    # The wheel can only hold files of its own folder, so the desktop application has copies.
    files[DESKTOP / "ui" / "tokenless.svg"] = files[BRAND / "tokenless.svg"]
    return files


def pictures() -> dict[Path, bytes]:
    files = {BRAND / f"icon-{tile.size}.png": png(tile) for tile in ICONS}
    application, favicon = png(APPLICATION), ico(FAVICON)
    files[BRAND / "icon-application.png"] = application
    files[BRAND / "favicon.ico"] = favicon
    files[DESKTOP / "ui" / "icon.png"] = application
    files[DESKTOP / "ui" / "favicon.ico"] = favicon
    return files


def main() -> None:
    for path, text in texts().items():
        path.write_text(text, encoding="utf-8", newline="\n")
    for path, data in pictures().items():
        path.write_bytes(data)
    print(f"Wrote {len(texts()) + len(pictures())} files")


if __name__ == "__main__":
    main()
