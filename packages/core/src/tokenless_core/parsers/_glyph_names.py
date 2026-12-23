"""Recover characters that PDFium cannot map, from the glyph names stored in the PDF.

PDFium has no function for glyph names. The names are in the font's `/Differences` table (read
with pypdf, BSD) or in the embedded font program (Type 1, or CFF through fontTools, MIT). They
state what a glyph is, so this is a lookup and never a guess; no usable name means no answer.
"""

from __future__ import annotations

import io
import logging
import re
import unicodedata
from collections import defaultdict
from typing import Any

from fontTools import agl
from fontTools.cffLib import CFFFontSet
from pypdf import PdfReader

_T1_ENTRY = re.compile(rb"dup\s+(\d+)\s*/(\S+)\s+put")
_T1_HEADER_BYTES = 64 * 1024
_MAX_DEPTH = 5
# TeX names for sizes and variants of one symbol: summationdisplay, parenleftBigg, parenleftbig3.
_VARIANT = re.compile(r"(?:display|text|wide|big+\d*|Big+\d*)(?:\.\d+)?$")
_NUMBERED = re.compile(r"a\d+")  # TeX bitmap and symbol fonts; also the names in Zapf Dingbats
_BLACKBOARD = re.compile(r"[A-Z]bbb")
# Names used by TeX fonts that the Adobe Glyph List does not define.
_TEX_NAMES = {
    "angbracketleft": "⟨", "angbracketright": "⟩", "arrowleftright": "↔", "barex": "|",
    "bardblex": "‖", "bardbl": "‖", "ceilingleft": "⌈", "ceilingright": "⌉", "contintegral": "∮",
    "coproduct": "∐", "diamondmath": "⋄", "ell": "ℓ", "epsilon1": "ϵ", "equivasymptotic": "≍",
    "floorleft": "⌊", "floorright": "⌋", "greaterorequalslant": "⩾", "greaterorsimilar": "≳",
    "hat": "ˆ", "latticetop": "⊤", "lessorequalslant": "⩽", "lessorsimilar": "≲",
    "logicaland": "⋀", "logicalor": "⋁", "negationslash": "\u0338", "nequal": "≠",
    "owner": "∋", "perpendicular": "⊥", "prime": "′", "product": "∏", "radical": "√",
    "dotacc": "˙", "ddotacc": "¨", "followsequal": "⪰", "precedesequal": "⪯",
    "radicallow": "√", "square": "□", "squaresolid": "■", "subsetnoteql": "⊊",
    "simequal": "≃", "squiggleright": "⇝", "summation": "∑", "tilde": "˜",
    "turnstileleft": "⊢", "turnstileright": "⊣", "vector": "\u20d7", "vextendsingle": "|",
    "vextenddouble": "‖", "intersection": "⋂", "union": "⋃", "circleplus": "⨁",
    "circlemultiply": "⨂", "integral": "∫", "parenleft": "(", "parenright": ")",
    "bracketleft": "[", "bracketright": "]", "braceleft": "{", "braceright": "}",
}  # fmt: skip
# Pieces that a tall delimiter is assembled from.
_PIECES = {
    "parenlefttp": "⎛", "parenleftex": "⎜", "parenleftbt": "⎝",
    "parenrighttp": "⎞", "parenrightex": "⎟", "parenrightbt": "⎠",
    "bracketlefttp": "⎡", "bracketleftex": "⎢", "bracketleftbt": "⎣",
    "bracketrighttp": "⎤", "bracketrightex": "⎥", "bracketrightbt": "⎦",
    "bracelefttp": "⎧", "braceleftmid": "⎨", "braceleftbt": "⎩", "braceex": "⎪",
    "bracerighttp": "⎫", "bracerightmid": "⎬", "bracerightbt": "⎭",
}  # fmt: skip


def name_to_text(name: str) -> str | None:
    """Text for a glyph name, or None when the name does not identify a character."""
    if name in _PIECES:
        return _PIECES[name]
    if _BLACKBOARD.fullmatch(name):
        return (
            unicodedata.lookup(f"DOUBLE-STRUCK CAPITAL {name[0]}")
            if name[0] in "CHNPQRZ"
            else (unicodedata.lookup(f"MATHEMATICAL DOUBLE-STRUCK CAPITAL {name[0]}"))
        )
    base = _VARIANT.sub("", name)
    if base in _TEX_NAMES and (base != name or not agl.toUnicode(name)):
        return _TEX_NAMES[base]
    text: str = agl.toUnicode(name) or agl.toUnicode(base)
    if not text or any("\ue000" <= char <= "\uf8ff" for char in text):
        return None
    return text


class GlyphNames:
    """Lazy per-document lookup. Damaged font data only means that characters stay unknown."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self._reader: PdfReader | None = None
        self._pages: dict[int, dict[str, list[dict[int, str]]]] = {}
        self._fonts: dict[object, dict[int, str]] = {}
        # Unicode maps of the fonts that name glyphs only by number.
        self._numbered: dict[str, bytes] = {}

    def is_guessed_dingbat(self, page_index: int, font: str, char: str) -> bool:
        """Whether PDFium made this dingbat up from a glyph number.

        It reads names such as `a50` as Zapf Dingbats: the box of LaTeX's symbol font becomes a
        star, without any error flag. The character is real if the font is a Dingbats font, or
        if the font's own Unicode map contains it.
        """
        if "dingbat" in font.lower():
            return False
        if page_index not in self._pages:
            self._pages[page_index] = self._page_fonts(page_index)
        unicode_map = self._numbered.get(font.split("+")[-1])
        return unicode_map is not None and b"%04X" % ord(char) not in unicode_map

    def lookup(self, page_index: int, font: str, code: int) -> str | None:
        if page_index not in self._pages:
            self._pages[page_index] = self._page_fonts(page_index)
        candidates = self._pages[page_index].get(font.split("+")[-1], [])
        # Fonts on a page can share a name; accept the answer only if those with this code agree.
        found = {encoding[code] for encoding in candidates if code in encoding}
        return name_to_text(found.pop()) if len(found) == 1 else None

    def _page_fonts(self, page_index: int) -> dict[str, list[dict[int, str]]]:
        fonts: dict[str, list[dict[int, str]]] = defaultdict(list)
        try:
            if self._reader is None:
                logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # may quote content
                self._reader = PdfReader(io.BytesIO(self._data))
            self._collect(self._reader.pages[page_index].get("/Resources"), fonts, 0)
        except MemoryError:
            raise  # a limit was reached; not a damaged font
        except Exception:
            return {}
        return fonts

    def _collect(self, resources: Any, fonts: dict[str, list[dict[int, str]]], depth: int) -> None:  # noqa: ANN401
        resources = _resolve(resources)
        if not resources or depth > _MAX_DEPTH:
            return
        for reference in (_resolve(resources.get("/Font")) or {}).values():
            font = _resolve(reference)
            name = str(font.get("/BaseFont", "")).lstrip("/").split("+")[-1]
            key = getattr(reference, "idnum", None) or id(font)
            if key not in self._fonts:
                self._fonts[key] = _encoding(font)
                if any(map(_NUMBERED.fullmatch, self._fonts[key].values())):
                    unicode_map = _resolve(font.get("/ToUnicode"))
                    known = unicode_map.get_data().upper() if unicode_map else b""
                    self._numbered[name] = self._numbered.get(name, b"") + known
            fonts[name].append(self._fonts[key])
        for reference in (_resolve(resources.get("/XObject")) or {}).values():
            item = _resolve(reference)
            if item.get("/Subtype") == "/Form":
                self._collect(item.get("/Resources"), fonts, depth + 1)


def _resolve(item: Any) -> Any:  # noqa: ANN401
    return item.get_object() if hasattr(item, "get_object") else item


def _encoding(font: Any) -> dict[int, str]:  # noqa: ANN401
    """Character code to glyph name: the font program first, then the PDF's own changes."""
    try:
        names = _program_encoding(_resolve(font.get("/FontDescriptor")) or {})
    except MemoryError:
        raise
    except Exception:
        names = {}
    encoding = _resolve(font.get("/Encoding"))
    code = 0
    for item in _resolve(encoding.get("/Differences")) or [] if hasattr(encoding, "get") else []:
        entry = _resolve(item)
        if isinstance(entry, int):
            code = int(entry)
        else:
            names[code] = str(entry).lstrip("/")
            code += 1
    return names


def _program_encoding(descriptor: Any) -> dict[int, str]:  # noqa: ANN401
    if "/FontFile" in descriptor:
        header = _resolve(descriptor["/FontFile"]).get_data()[:_T1_HEADER_BYTES]
        return {int(code): name.decode("latin-1") for code, name in _T1_ENTRY.findall(header)}
    if "/FontFile3" in descriptor:
        fonts = CFFFontSet()
        fonts.decompile(io.BytesIO(_resolve(descriptor["/FontFile3"]).get_data()), None)
        encoding = fonts.topDictIndex[0].Encoding
        if isinstance(encoding, list):
            return {code: name for code, name in enumerate(encoding) if name != ".notdef"}
    return {}
