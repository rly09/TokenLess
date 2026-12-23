"""Running header/footer detection.

A line is removed only when all of this holds:
  * it sits in the top or bottom margin band,
  * the same text recurs at the same height on enough pages (all, odd or even),
  * every number that changes between pages follows the page index, and
  * blank space separates it from the page body, which must not be empty without it.
One copy of any wording is kept in the output, so the information itself is not lost.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from tokenless_core.config import FurnitureOptions
from tokenless_core.models import Document, Line, LossClass, Page, Transformation
from tokenless_core.normalization.geometry import share_row

_DIGITS = re.compile(r"\d+")
_PAGE_WORDS = re.compile(r"\b(?:page|slide|of)\b", re.IGNORECASE)
_WORD = re.compile(r"[^\W\d_]{2,}")


@dataclass(frozen=True, slots=True)
class Furniture:
    line_ids: frozenset[str]
    running_text: tuple[str, ...]
    transformations: tuple[Transformation, ...]


@dataclass(frozen=True, slots=True)
class _Candidate:
    page: Page
    line: Line
    top: bool

    @property
    def text(self) -> str:
        return " ".join(self.line.text.split())


def detect_furniture(document: Document, options: FurnitureOptions) -> Furniture:
    if not options.enabled:
        return Furniture(frozenset(), (), ())
    groups: dict[tuple[bool, str], list[_Candidate]] = defaultdict(list)
    for page in document.pages:
        for candidate in _margin_lines(page, options):
            groups[(candidate.top, _DIGITS.sub("#", candidate.text))].append(candidate)

    page_numbers = [page.number for page in document.pages]
    accepted: list[_Candidate] = []
    for members in groups.values():
        for cluster in _by_height(members, options.y_tolerance):
            if _recurs(cluster, page_numbers, options) and _numbers_follow_pages(cluster):
                accepted.extend(cluster)

    removed = _drop_ambiguous(accepted, options.min_gap)
    removed.sort(key=lambda c: (c.page.number, c.line.bbox.y0, c.line.bbox.x0))
    return Furniture(
        line_ids=frozenset(c.line.id for c in removed),
        running_text=_running_text(removed, len(document.pages)),
        transformations=tuple(
            Transformation(
                type="remove_running_header_footer",
                loss_class=LossClass.REVERSIBLE,
                page_number=c.page.number,
                source_ids=(c.line.id,),
                removed=c.line.text,
            )
            for c in removed
        ),
    )


def _drop_ambiguous(accepted: list[_Candidate], min_gap: float) -> list[_Candidate]:
    """Discard whole patterns when any copy might belong to the page body.

    Repeats until stable: once a line is known to be body text, the lines that touch it
    become suspect too. A repeated table header above a repeated first row is an example.
    """
    remaining = accepted
    while remaining:
        ids = {c.line.id for c in remaining}
        ambiguous = {_pattern(c) for c in remaining if not _is_isolated(c, ids, min_gap)}
        # Removing a pattern must not blank most of the pages it appears on.
        pages: dict[tuple[bool, str], list[bool]] = defaultdict(list)
        for candidate in remaining:
            pages[_pattern(candidate)].append(_has_other_text(candidate.page, ids))
        ambiguous |= {key for key, kept in pages.items() if 2 * sum(kept) < len(kept)}
        if not ambiguous:
            break
        remaining = [c for c in remaining if _pattern(c) not in ambiguous]
    return remaining


def _has_other_text(page: Page, ids: set[str]) -> bool:
    return any(
        block.table is not None or any(line.id not in ids for line in block.lines)
        for block in page.blocks
    )


def _pattern(candidate: _Candidate) -> tuple[bool, str]:
    return (candidate.top, _DIGITS.sub("#", candidate.text))


def _margin_lines(page: Page, options: FurnitureOptions) -> list[_Candidate]:
    top_limit = page.height * options.margin_fraction
    bottom_limit = page.height - top_limit
    return [
        _Candidate(page, line, top=line.bbox.y1 <= top_limit)
        for block in page.blocks
        for line in block.lines
        if line.horizontal and (line.bbox.y1 <= top_limit or line.bbox.y0 >= bottom_limit)
    ]


def _by_height(members: list[_Candidate], tolerance: float) -> list[list[_Candidate]]:
    clusters: list[list[_Candidate]] = []
    for member in sorted(members, key=lambda c: (c.line.bbox.y0, c.page.number)):
        if clusters and member.line.bbox.y0 - clusters[-1][0].line.bbox.y0 <= tolerance:
            clusters[-1].append(member)
        else:
            clusters.append([member])
    return clusters


def _recurs(cluster: list[_Candidate], page_numbers: list[int], options: FurnitureOptions) -> bool:
    seen = [c.page.number for c in cluster]
    if len(set(seen)) != len(seen) or len(seen) < options.min_pages:
        return False
    eligible = [page_numbers]
    if len({number % 2 for number in seen}) == 1:
        eligible.append([number for number in page_numbers if number % 2 == seen[0] % 2])
    return any(len(seen) >= options.min_page_fraction * len(pages) for pages in eligible)


def _numbers_follow_pages(cluster: list[_Candidate]) -> bool:
    """Reject values that merely look alike, such as totals at the foot of each page."""
    columns = zip(*(_DIGITS.findall(c.text) for c in cluster), strict=True)
    for column in columns:
        values = [int(value) for value in column]
        offsets = {value - c.page.number for value, c in zip(values, cluster, strict=True)}
        if len(set(values)) > 1 and len(offsets) > 1:
            return False
    return True


def _is_isolated(candidate: _Candidate, accepted_ids: set[str], min_gap: float) -> bool:
    box = candidate.line.bbox
    required = min_gap * candidate.line.font_size
    for block in candidate.page.blocks:
        others = (
            [
                line.bbox
                for line in block.lines
                # Row-mates, such as a changing section title beside a page number, are
                # equally far from the body, so they are not evidence against removal.
                if line.id not in accepted_ids and not share_row(line, candidate.line)
            ]
            if block.table is None
            else [block.bbox]
        )
        for other in others:
            gap = other.y0 - box.y1 if candidate.top else box.y0 - other.y1
            if gap < required:
                return False
    return True


def _running_text(removed: list[_Candidate], page_count: int) -> tuple[str, ...]:
    groups: dict[tuple[bool, str], list[_Candidate]] = defaultdict(list)
    for candidate in removed:
        groups[_pattern(candidate)].append(candidate)
    notes: list[str] = []
    for members in groups.values():
        columns = list(zip(*(_DIGITS.findall(c.text) for c in members), strict=True))
        # "Page 3 of 12" adds nothing to the page markers; "Vol. 7" does.
        fixed = [column[0] for column in columns if len(set(column)) == 1]
        informative_number = any(int(number) != page_count for number in fixed)
        first = members[0]
        if informative_number or _WORD.search(_PAGE_WORDS.sub("", first.text)):
            notes.append(f"Repeated on pages, first on p{first.page.number}: {first.text}")
        for column in columns:
            offset = int(column[0]) - first.page.number
            if len(set(column)) > 1 and offset:
                # Cross-references such as "see page 37" use the printed label.
                notes.append(f"Printed page number = PDF page {offset:+d}")
    return tuple(dict.fromkeys(notes))
