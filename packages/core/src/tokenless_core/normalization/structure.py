"""Combine the layout steps on one page: paragraphs, notes, captions, then interrupted text.

Each step divides or joins groups of source lines. None of them changes, adds or drops a line, so
every result still names the lines that it came from.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tokenless_core.models import Block, BlockType, CaptionLink, FootnoteLink, Page, SourceBlock
from tokenless_core.normalization.blocks import DocumentStyle, classify
from tokenless_core.normalization.captions import Caption, find_captions
from tokenless_core.normalization.footnotes import Note, find_footnotes
from tokenless_core.normalization.geometry import visual_rows
from tokenless_core.normalization.paragraphs import join_interrupted, split_paragraphs


@dataclass(frozen=True, slots=True)
class PageStructure:
    pieces: tuple[SourceBlock, ...]
    kinds: Mapping[str, BlockType]  # by piece
    notes: tuple[Note, ...]
    captions: tuple[Caption, ...]

    def links(
        self, blocks: Sequence[Block]
    ) -> tuple[tuple[FootnoteLink, ...], tuple[CaptionLink, ...]]:
        """The same relations between the finished blocks."""
        by_source = {source: block.id for block in blocks for source in block.source_ids}
        by_piece = {}
        for piece in self.pieces:
            sources = [piece.id, *(line.id for line in piece.lines)]
            block = next((by_source[s] for s in sources if s in by_source), None)
            if block is not None:
                by_piece[piece.id] = block
        footnotes = tuple(
            FootnoteLink(
                note.marker,
                by_piece[note.piece_id],
                _unique(by_source, note.reference_line_ids),
                note.reference_line_ids,
            )
            for note in self.notes
            if note.piece_id in by_piece
        )
        captions = tuple(
            CaptionLink(
                caption.label,
                caption.kind,
                by_piece[caption.piece_id],
                caption.target_bbox,
                _unique(by_piece, caption.target_ids),
            )
            for caption in self.captions
            if caption.piece_id in by_piece
        )
        return footnotes, captions


def analyse_structure(
    page: Page, ordered: Sequence[SourceBlock], skip: frozenset[str], style: DocumentStyle
) -> PageStructure:
    pieces = [piece for piece in ordered if piece.table is not None or not _skipped(piece, skip)]
    pieces = split_paragraphs(pieces)
    pieces, notes = find_footnotes(page, pieces, style.body_size)
    note_ids = {note.piece_id for note in notes}
    text = [piece for piece in pieces if piece.id not in note_ids]
    found, captions = find_captions(page, text, style.body_size)
    if captions:
        pieces = _beside_tables(_restore(pieces, text, found), captions)
    kinds = dict.fromkeys(note_ids, BlockType.FOOTNOTE)
    kinds.update({caption.piece_id: BlockType.CAPTION for caption in captions})
    aside = {*kinds, *(target for caption in captions for target in caption.target_ids)}

    def is_body(piece: SourceBlock) -> bool:
        if piece.table is not None:
            return False
        kind, _ = classify(list(piece.lines), visual_rows(piece.lines), style)
        return kind in (BlockType.PARAGRAPH, BlockType.LIST)

    pieces = join_interrupted(pieces, frozenset(aside), is_body)
    return PageStructure(tuple(pieces), kinds, tuple(notes), tuple(captions))


def _skipped(piece: SourceBlock, skip: frozenset[str]) -> bool:
    return all(line.id in skip for line in piece.lines)


def _restore(
    pieces: Sequence[SourceBlock], before: Sequence[SourceBlock], after: Sequence[SourceBlock]
) -> list[SourceBlock]:
    """Put the notes back between the pieces that `find_captions` divided and joined."""
    first_line = {piece.lines[0].id if piece.lines else piece.id: piece for piece in after}
    given = {piece.id for piece in before}
    result: list[SourceBlock] = []
    for piece in pieces:
        if piece.id not in given:
            result.append(piece)
            continue
        keys = [line.id for line in piece.lines] or [piece.id]
        result.extend(first_line[key] for key in keys if key in first_line)
    return result


def _beside_tables(pieces: Sequence[SourceBlock], captions: Sequence[Caption]) -> list[SourceBlock]:
    """Put each table caption next to its table.

    A short caption above a table across the page has the place of the first column, so the other
    columns would come between the two. Pieces that stand between them on the page stay there:
    they are parts of the title or of the table.
    """
    result = list(pieces)
    for caption in captions:
        if caption.kind != "table" or caption.target_bbox is None:
            continue
        rows = [index for index, piece in enumerate(result) if piece.id in caption.target_ids]
        place = next(i for i, piece in enumerate(result) if piece.id == caption.piece_id)
        if not rows:
            continue
        box = result[place].bbox
        if box.y0 < caption.target_bbox.y0:
            between = result[place + 1 : rows[0]]
            if between and all(_middle(piece) < box.y0 for piece in between):
                result.insert(rows[0] - 1, result.pop(place))
        else:
            between = result[rows[-1] + 1 : place]
            if between and all(_middle(piece) > box.y1 for piece in between):
                result.insert(rows[-1] + 1, result.pop(place))
    return result


def _middle(piece: SourceBlock) -> float:
    return (piece.bbox.y0 + piece.bbox.y1) / 2


def _unique(names: Mapping[str, str], keys: Sequence[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(names[key] for key in keys if key in names))
