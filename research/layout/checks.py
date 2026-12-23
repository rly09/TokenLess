"""Score one version of the engine against pages read by eye (`layout_checks.json`).

The same code scores old and new versions, so it reads only what both have: the text blocks of a
page. Links between notes, captions and figures exist only in the new version; `getattr` finds none
in the old one, which therefore scores zero there by construction.

Text is compared without spaces, hyphens and script marks, because word joining is tested elsewhere.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from itertools import combinations, pairwise
from typing import Any

_IGNORED = re.compile(r"[\s\-\u2010\u00ad|\\*^_{}]|\ufffd")
_MIN_OVERLAP = 0.5  # intersection over union of a figure and its box read by eye


def tight(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("\u2212", "-").replace("\u2014", "\u2013")
    text = text.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return _IGNORED.sub("", text).lower()


def score_page(truth: dict[str, Any], page: Any, size: tuple[float, float]) -> dict[str, Any]:  # noqa: ANN401
    texts = [tight(block.text) for block in page.blocks]
    result: dict[str, Any] = {"name": truth["name"], "page": truth["page"], "set": truth["set"]}
    result["order"], result["order_all_pairs"], result["not_found"] = _order(
        truth["order"], "".join(texts)
    )
    result["joins"] = _count(truth["joins"], lambda j: tight(j[0]) + tight(j[1]) in "".join(texts))
    result["paragraphs"] = _count(truth["paragraphs"], lambda p: _is_block(texts, p[0], p[1]))
    result["footnotes_separate"] = _count(
        truth["footnotes"], lambda n: _is_block(texts, n["marker"] + n["start"], n["end"])
    )
    result["footnotes_linked"] = _count(truth["footnotes"], lambda n: _is_linked(n, page))
    result["captions_separate"] = _count(
        truth["captions"], lambda c: _is_block(texts, c["start"], c["end"])
    )
    with_target = [c for c in truth["captions"] if "cell" in c or "figure" in c]
    result["captions_linked"] = _count(with_target, lambda c: _has_target(c, page, size))
    result["false_captions"] = _count(truth["not_captions"], lambda s: _is_caption(s, page))
    # Every link on these pages was read by eye, so a surplus is wrong.
    result["footnotes_found"] = len(getattr(page, "footnotes", ()))
    result["captions_found"] = len(getattr(page, "captions", ()))
    return result


def _count(items: Sequence[Any], holds: Any) -> list[int]:  # noqa: ANN401
    return [sum(bool(holds(item)) for item in items), len(items)]


def _order(phrases: list[str], text: str) -> tuple[list[int], list[int], list[str]]:
    """Neighbouring pairs and all pairs in the right order, and phrases that were not found.

    All pairs also show interleaved columns, where neighbours can stay in order by chance.
    """
    places = [text.find(tight(phrase)) for phrase in phrases]
    missing = [phrase for phrase, place in zip(phrases, places, strict=True) if place < 0]
    right = sum(0 <= a < b for a, b in pairwise(places))
    pairs = [0 <= a < b for a, b in combinations(places, 2)]
    return [right, max(len(phrases) - 1, 0)], [sum(pairs), len(pairs)], missing


def _is_block(texts: list[str], start: str, end: str) -> bool:
    """One block holds exactly this passage: nothing before it, nothing after it."""
    return any(t.startswith(tight(start)) and t.endswith(tight(end)) for t in texts)


def _text(page: Any, block_id: str) -> str:  # noqa: ANN401
    return next((tight(b.text) for b in page.blocks if b.id == block_id), "")


def _is_linked(note: dict[str, str], page: Any) -> bool:  # noqa: ANN401
    """The note points to a block in which its marker follows the words read by eye."""
    for link in getattr(page, "footnotes", ()):
        if link.marker == note["marker"] and tight(note["start"]) in _text(page, link.block_id):
            wanted = tight(note["reference"]) if note["reference"] else None
            if wanted is None:
                return True
            return any(wanted + link.marker in _text(page, b) for b in link.reference_ids)
    return False


def _is_caption(start: str, page: Any) -> bool:  # noqa: ANN401
    ids = {link.block_id for link in getattr(page, "captions", ())}
    return any(b.id in ids and tight(b.text).startswith(tight(start)) for b in page.blocks)


def _has_target(caption: dict[str, Any], page: Any, size: tuple[float, float]) -> bool:  # noqa: ANN401
    for link in getattr(page, "captions", ()):
        if not _text(page, link.block_id).startswith(tight(caption["start"])):
            continue
        if "cell" in caption:
            return any(tight(caption["cell"]) in _text(page, b) for b in link.target_ids)
        if link.target_bbox is None:
            return False
        x0, y0, x1, y1 = caption["figure"]
        wanted = (x0 * size[0], y0 * size[1], x1 * size[0], y1 * size[1])
        return _overlap(wanted, tuple(link.target_bbox)) >= _MIN_OVERLAP
    return False


def _overlap(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    shared = width * height
    return shared / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - shared)
