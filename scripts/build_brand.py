"""Draw the Pannier identity, and write every file that shows it (brand/README.md).

    python scripts/build_brand.py

The geometry below is the only source of the logo and the icons. No font is used for them, and
nothing but the standard library is needed. It also copies the design system (tokens, controls and
typeface) into the desktop application, because a wheel can only hold files of its own folder.
"""

from __future__ import annotations

import math
import struct
import zlib
from dataclasses import astuple, dataclass, replace
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BRAND = REPO_ROOT / "brand"
DESKTOP = REPO_ROOT / "packages" / "desktop" / "src" / "tokenless_desktop"

SPRUCE = "#0e3b36"  # --frame: the rack on light grounds, and the ground of the icon
MIST = "#eaf3f0"  # --on-frame: the rack on dark grounds
BAG = "#ffbe1a"  # --bag: always the bag, and nothing else

Point = tuple[float, float]
Corner = tuple[Point, Point, Point]  # where it begins, its sharp point, where it ends


@dataclass(frozen=True)
class Block:
    """A rectangle, with the radius of each corner."""

    x: float
    y: float
    width: float
    height: float
    top_left: float = 0
    top_right: float = 0
    low_right: float = 0
    low_left: float = 0

    def scaled(self, scale: float, x: float = 0, y: float = 0) -> Block:
        moved = Block(*(scale * value for value in astuple(self)))
        return replace(moved, x=moved.x + x, y=moved.y + y)

    def path(self) -> str:
        left, top, right, foot = self.x, self.y, self.x + self.width, self.y + self.height
        turns = (
            (self.top_right, (right - self.top_right, top), (right, top + self.top_right)),
            (self.low_right, (right, foot - self.low_right), (right - self.low_right, foot)),
            (self.low_left, (left + self.low_left, foot), (left, foot - self.low_left)),
            (self.top_left, (left, top + self.top_left), (left + self.top_left, top)),
        )
        path = f"M{_pair((left + self.top_left, top))}"
        for radius, begin, end in turns:
            path += f"L{_pair(begin)}"
            path += f"A{_number(radius)} {_number(radius)} 0 0 1 {_pair(end)}" if radius else ""
        return path + "z"


# A rack, and a bag that hangs from it. Together they are a P. The bag is cut away on one side, as
# a real one is for the heel. The square has 16 units, so the mark is sharp at multiples of 16 px.
UNITS = 16
RACK = (Block(0, 0, 4, 16), Block(4, 0, 12, 3, top_right=3))
HANGING = Block(5, 4, 11, 8, low_right=5, low_left=1)


@dataclass(frozen=True)
class Cut:
    """The proportions of the letters, in the units of a lockup whose mark is 16 high."""

    x_height: float
    upright: float  # thickness of upright lines
    level: float  # thickness of level lines, thinner because they look heavier
    space: float  # between two upright lines of different letters


CUT = Cut(x_height=10.6, upright=3, level=2.5, space=2.3)
ROUND = 0.6  # how full a corner is. A circle has 0.55


def rack_path(scale: float = 1, x: float = 0, y: float = 0) -> str:
    return "".join(block.scaled(scale, x, y).path() for block in RACK)


def bag_path(scale: float = 1, x: float = 0, y: float = 0) -> str:
    return HANGING.scaled(scale, x, y).path()


def _pair(point: Point) -> str:
    return f"{_number(point[0])} {_number(point[1])}"


def _number(value: float) -> str:
    return f"{round(value, 2) + 0:g}"


def _polygon(points: list[Point]) -> str:
    return "M" + "L".join(f"{_number(x)} {_number(y)}" for x, y in points) + "z"


class Wordmark:
    """Draws "annier" from left to right, after the mark. Heights are measured from the baseline."""

    def __init__(self, cut: Cut, x: float, baseline: float) -> None:
        self.cut = cut
        self.x = x
        self.baseline = baseline
        self.path = ""

    def draw(self) -> str:
        self._a()
        self._n()
        self._n()
        self._i()
        self._e()
        self._r()
        return self.path

    # The letters. `self.x` is the left edge.

    def _a(self) -> None:
        width = 0.94 * self.cut.x_height
        left, right, bottom, top = self._frame(width)
        radius = self._radius()
        corners = [(left, bottom), (right, bottom), (right, top), (left, top)]
        self._stroke(corners, [radius, 0, 0, radius], closed=True)
        self._advance(width, 1)

    def _n(self) -> None:
        width = 0.9 * self.cut.x_height
        left, right, _, top = self._frame(width)
        self._box(0, 0, self.cut.upright, self.cut.x_height)
        self._stroke([(left, top), (right, top), (right, 0)], [0, self._radius(), 0])
        self._advance(width, 1)

    def _i(self) -> None:
        cut = self.cut
        self._box(0, 0, cut.upright, cut.x_height)
        self._box(0, 16 - cut.upright, cut.upright, cut.upright)
        self._advance(cut.upright, 0.85)

    def _e(self) -> None:
        width = 0.96 * self.cut.x_height
        left, right, bottom, top = self._frame(width)
        middle = 0.47 * self.cut.x_height
        radius = self._radius()
        line = [(left, middle), (right, middle), (right, top), (left, top), (left, bottom)]
        end = width - 0.08 * self.cut.x_height
        self._stroke([*line, (end, bottom)], [0, 0, radius, radius, radius, 0])
        self._advance(width, 0.85)

    def _r(self) -> None:
        cut = self.cut
        width = 0.6 * cut.x_height
        self._box(0, 0, cut.upright, cut.x_height)
        self._box(cut.upright, cut.x_height - cut.level, width - cut.upright, cut.level)
        self._advance(width, 0)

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


def lockup() -> tuple[str, float]:
    """The rack and the letters, 16 units high, and the width. The mark is the P of the name."""
    word = Wordmark(CUT, 16 + 0.8 * CUT.space, 16)
    path = rack_path() + word.draw()
    return path, round(word.x + 0.005, 2)


# SVG


def svg(paths: str, width: float, height: float, title: str = "Pannier") -> str:
    size = f'width="{_number(width)}" height="{_number(height)}"'
    box = f'viewBox="0 0 {_number(width)} {_number(height)}"'
    head = f'<svg xmlns="http://www.w3.org/2000/svg" {size} {box} role="img" aria-label="{title}">'
    return f"{head}\n{paths}\n</svg>\n"


def _path(color: str, path: str) -> str:
    return f'<path fill="{color}" d="{path}"/>'


def sprite() -> str:
    """What the interfaces show with <use>. The rack takes the colour of the text around it."""
    logo, width = lockup()
    bag = _path(f"var(--bag, {BAG})", bag_path())
    symbols = "".join(
        f'<symbol id="{name}" viewBox="0 0 {_number(wide)} 16">'
        f"{_path('currentColor', path)}{bag}</symbol>\n"
        for name, wide, path in (("mark", UNITS, rack_path()), ("logo", width, logo))
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg">\n{symbols}</svg>\n'


# The icon: the mark on a tile, so that it is visible on light and on dark toolbars


@dataclass(frozen=True)
class Tile:
    """All straight edges lie on whole pixels, so that no line of the mark is blurred."""

    size: int
    stem: int
    bar: int
    gap: int
    bag: tuple[int, int, int, int]  # width, height, radius of the outer and the inner corner
    height: int
    margin: int = 0  # transparent, around the tile

    def rack(self) -> tuple[Block, Block]:
        left, top = self._corner()
        width = self.stem + self.gap + self.bag[0]
        return (
            Block(left, top, self.stem, self.height),
            Block(left + self.stem, top, width - self.stem, self.bar, top_right=self.bar),
        )

    def hanging(self) -> Block:
        left, top = self._corner()
        width, height, outer, inner = self.bag
        place = (left + self.stem + self.gap, top + self.bar + self.gap)
        return Block(*place, width, height, low_right=outer, low_left=inner)

    def _corner(self) -> tuple[int, int]:
        width = self.stem + self.gap + self.bag[0]
        return (self.size - width) // 2, (self.size - self.height) // 2


def _regular(size: int, unit: int, margin: int = 0) -> Tile:
    bag = (11 * unit, 8 * unit, 5 * unit, unit)
    return Tile(size, 4 * unit, 3 * unit, unit, bag, 16 * unit, margin)


ICONS = (
    Tile(16, 3, 2, 1, (6, 5, 3, 0), 10),
    Tile(32, 5, 4, 1, (14, 10, 6, 1), 20),
    _regular(48, 2),
    _regular(128, 5),
    _regular(512, 20),
)
# With the free border that macOS expects around the icon of a program.
APPLICATION = _regular(1024, 32, margin=100)
FAVICON = ICONS[:3]
CORNER = 7 / 32  # radius of the tile, as a share of its width


def icon_svg() -> str:
    tile = f'<rect width="128" height="128" rx="28" fill="{SPRUCE}"/>'
    head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
    mark = _path(MIST, rack_path(5, 24, 24)) + _path(BAG, bag_path(5, 24, 24))
    return f"{head}\n{tile}\n{mark}\n</svg>\n"


_STEPS = 16  # lines that are measured in each row of pixels


def _cover(size: int, y: int, block: Block) -> list[tuple[int, int, float]]:
    """Runs of pixels that a block covers in row `y`: from, to, and how much of each pixel."""
    ends = []
    for step in range(_STEPS):
        height = y + (step + 0.5) / _STEPS
        if not block.y < height < block.y + block.height:
            continue
        down, up = height - block.y, block.y + block.height - height
        left = max(_inset(block.top_left, down), _inset(block.low_left, up))
        right = max(_inset(block.top_right, down), _inset(block.low_right, up))
        ends.append((block.x + left, block.x + block.width - right))
    if not ends:
        return []
    share = len(ends) / _STEPS
    inner = (int(max(a for a, _ in ends) + 0.9999), int(min(b for _, b in ends)))
    outer = (int(min(a for a, _ in ends)), min(size, int(max(b for _, b in ends) + 0.9999)))
    runs = [(*inner, share)] if inner[1] > inner[0] else []
    for x in [*range(outer[0], inner[0]), *range(max(inner), outer[1])]:
        part = sum(max(0.0, min(b, x + 1) - max(a, x)) for a, b in ends) / _STEPS
        runs.append((x, x + 1, part))
    return runs


def _inset(radius: float, distance: float) -> float:
    """How far a round corner is from the side, at a distance from the end of a block."""
    if distance >= radius:
        return 0.0
    return radius - math.sqrt(radius**2 - (radius - distance) ** 2)


def pixels(tile: Tile) -> bytes:
    """Rows of a PNG: a byte for the filter, then red, green, blue and alpha of each pixel."""
    size, side = tile.size, tile.size - 2 * tile.margin
    ground = Block(tile.margin, tile.margin, side, side, *[side * CORNER] * 4)
    spruce, mist, yellow = (bytes.fromhex(color[1:]) for color in (SPRUCE, MIST, BAG))
    rows: list[bytes] = []
    known: dict[str, bytes] = {}
    for y in range(size):
        under = _cover(size, y, ground)
        over = [(run, mist) for block in tile.rack() for run in _cover(size, y, block)]
        over += [(run, yellow) for run in _cover(size, y, tile.hanging())]
        key = repr((under, over))
        if key not in known:
            row = bytearray((spruce + b"\0") * size)
            for first, last, share in under:
                row[4 * first : 4 * last] = (spruce + bytes([round(255 * share)])) * (last - first)
            for (first, last, share), color in over:
                mixed = bytes(
                    round(old + (new - old) * share) for old, new in zip(spruce, color, strict=True)
                )
                row[4 * first : 4 * last] = (mixed + b"\xff") * (last - first)
            known[key] = b"\0" + bytes(row)
        rows.append(known[key])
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


SHARED = ("tokens.css", "controls.css")  # the design system, written by hand in brand/
FONT = Path("fonts") / "anek-latin.woff2"


def texts() -> dict[Path, str]:
    logo, width = lockup()
    files = {BRAND / "pannier.svg": sprite(), BRAND / "icon.svg": icon_svg()}
    for ground, color in (("light", SPRUCE), ("dark", MIST)):
        bag = _path(BAG, bag_path())
        files[BRAND / f"logo-on-{ground}.svg"] = svg(_path(color, logo) + bag, width, 16)
        files[BRAND / f"mark-on-{ground}.svg"] = svg(_path(color, rack_path()) + bag, 16, 16)
    # The wheel can only hold files of its own folder, so the desktop application has copies.
    files[DESKTOP / "ui" / "pannier.svg"] = files[BRAND / "pannier.svg"]
    for name in SHARED:
        files[DESKTOP / "ui" / name] = (BRAND / name).read_text(encoding="utf-8")
    license_text = (BRAND / FONT.with_name("OFL.txt")).read_text(encoding="utf-8")
    files[DESKTOP / "ui" / FONT.with_name("OFL.txt")] = license_text
    return files


def pictures() -> dict[Path, bytes]:
    files = {BRAND / f"icon-{tile.size}.png": png(tile) for tile in ICONS}
    application, favicon = png(APPLICATION), ico(FAVICON)
    files[BRAND / "icon-application.png"] = application
    files[BRAND / "favicon.ico"] = favicon
    files[DESKTOP / "ui" / "icon.png"] = application
    files[DESKTOP / "ui" / "favicon.ico"] = favicon
    files[DESKTOP / "ui" / FONT] = (BRAND / FONT).read_bytes()
    return files


def main() -> None:
    for path, text in texts().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    for path, data in pictures().items():
        path.write_bytes(data)
    print(f"Wrote {len(texts()) + len(pictures())} files")


if __name__ == "__main__":
    main()
