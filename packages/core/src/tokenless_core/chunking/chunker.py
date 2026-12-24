"""Structural chunking: sections, then paragraphs, then sentences.

The document becomes a list of atoms, small groups of spans that should not be divided. Atoms are
then packed into chunks. Every character of every block is in at least one chunk.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from tokenless_core.chunking.models import Chunk, Span
from tokenless_core.chunking.sentences import divide, ends_sentence, sentence_starts
from tokenless_core.config import ChunkingOptions
from tokenless_core.models import Block, BlockType, OptimizedDocument
from tokenless_core.serialization.markdown import render_block

CHUNKER_VERSION = "1"

_MAX_HEADING_CHARS = 160
_MAX_FIRST_ROW_CHARS = 200
_BULLET = re.compile(r"^\s*[-•◦‣▪■●○*]\s")
_PAGE_LABEL = re.compile(r"^\d+\s+|\s+\d+$")
_PROSE = (BlockType.PARAGRAPH, BlockType.LIST)
_BY_LINE = (BlockType.CODE, BlockType.ROWS, BlockType.LIST)


@dataclass(slots=True)
class _Atom:
    spans: list[Span]
    notes: list[Span] = field(default_factory=list)
    level: int = 0  # heading level if a section starts here
    path: tuple[str, ...] = ()
    glued: bool = False  # belongs to the atom before it
    group_size: int = 0  # characters of the caption and table that start here
    lead_in: tuple[Span, ...] = ()  # repeated if a chunk starts here, inside a divided table

    @property
    def size(self) -> int:
        return sum(len(span.text) for span in (*self.spans, *self.notes))


def chunk_document(
    document: OptimizedDocument, options: ChunkingOptions | None = None
) -> tuple[Chunk, ...]:
    active = options or ChunkingOptions()
    atoms = _atoms(document, active)
    return tuple(
        Chunk(order, *_contents(group)) for order, group in enumerate(_pack(atoms, active))
    )


def block_text(block: Block) -> str:
    """Markdown of a block. Code has no fences: many short blocks would each get their own."""
    return block.text if block.type is BlockType.CODE else render_block(block)


# --- Atoms ---


def _atoms(document: OptimizedDocument, options: ChunkingOptions) -> list[_Atom]:
    notes, detached = _notes_by_reference(document, options)
    blocks = [b for page in document.pages for b in page.blocks if b.id not in detached]
    running = _running_headings(blocks, len(document.pages))
    captions = {
        target: link.block_id
        for page in document.pages
        for link in page.captions
        for target in link.target_ids
    }
    by_id = {block.id: block for block in blocks}
    atoms: list[_Atom] = []
    first_atom: dict[str, int] = {}
    path: list[tuple[int, str]] = []
    row_start: Block | None = None
    for block in blocks:
        level = 0
        if _starts_section(block, running):
            level = block.heading_level
            path = [item for item in path if item[0] < level] + [(level, _title(block))]
        if block.type is not BlockType.ROWS:
            row_start = None
        elif row_start is None:
            row_start = block
        caption = by_id.get(captions.get(block.id, ""))
        first_atom[block.id] = len(atoms)
        for number, atom in enumerate(_divide_block(block, notes[block.id], options)):
            atom.level = level if number == 0 else 0
            atom.path = tuple(title for _, title in path)
            atom.lead_in = _lead_in(block, number, caption, row_start)
            atoms.append(atom)
    _glue_captions(document, atoms, first_atom, options)
    return atoms


def _notes_by_reference(
    document: OptimizedDocument, options: ChunkingOptions
) -> tuple[defaultdict[str, list[tuple[str, Span]]], set[str]]:
    """Notes to attach, by the block that refers to them, and the IDs of these notes.

    A note without a known reference, or one as long as a chunk, stays at its place in the text.
    """
    notes: defaultdict[str, list[tuple[str, Span]]] = defaultdict(list)
    detached = set()
    for page in document.pages:
        by_id = {block.id: block for block in page.blocks}
        for link in page.footnotes:
            note = by_id[link.block_id]
            references = [r for r in link.reference_ids if r in by_id and r != note.id]
            if not references or len(note.text) > options.max_chars // 2:
                continue
            detached.add(note.id)
            for reference in references:
                notes[reference].append((link.marker, _whole(note)))
    # A note that is referred to only by another note must not disappear with it.
    lost = [block_id for block_id in notes if block_id in detached]
    for block_id in lost:
        detached -= {span.block_id for _, span in notes[block_id]}
    return notes, detached


def _running_headings(blocks: Sequence[Block], page_count: int) -> set[str]:
    """Heading texts on many pages are page furniture or labels, not sections."""
    pages = defaultdict(set)
    for block in blocks:
        if block.type is BlockType.HEADING:
            pages[_without_page_label(block.text)].add(block.page_number)
    return {text for text, found in pages.items() if len(found) >= max(4, page_count / 10)}


def _without_page_label(text: str) -> str:
    """ "36 Annual Report 2022" and "Annual Report 2022 37" are the same running title."""
    shorter = _PAGE_LABEL.sub("", text)
    return shorter if len(shorter.split()) >= 3 else text


def _starts_section(block: Block, running: set[str]) -> bool:
    return (
        block.type is BlockType.HEADING
        and len(block.text) <= _MAX_HEADING_CHARS
        and any(char.isalpha() for char in block.text)
        and not _BULLET.match(block.text)
        and _without_page_label(block.text) not in running
    )


def _title(block: Block) -> str:
    return " ".join(block.text.split())


def _divide_block(
    block: Block, notes: Sequence[tuple[str, Span]], options: ChunkingOptions
) -> list[_Atom]:
    text = block_text(block)
    ranges = [(0, len(text))]
    if len(text) > options.max_chars:
        ranges = divide(text, _starts(block, text), options.target_chars, options.max_chars)
    atoms = [
        _Atom([Span(block.id, block.page_number, block.type, start, end, text[start:end])])
        for start, end in ranges
    ]
    for marker, note in notes:
        _place_of(marker, atoms).notes.append(note)
    return atoms


def _starts(block: Block, text: str) -> list[int]:
    by_line = block.type is BlockType.TABLE or (block.type in _BY_LINE and "\n" in text)
    if not by_line:
        return sentence_starts(text)
    starts = [0, *(match.end() for match in re.finditer(r"\n", text))]
    # The header row of a table and the line below it stay with the first row.
    return [0, *starts[3:]] if block.type is BlockType.TABLE else starts


def _place_of(marker: str, atoms: Sequence[_Atom]) -> _Atom:
    if marker:
        mark = re.compile(
            r"\^(?:\{[^}]*" + re.escape(marker) + r"[^}]*\}|" + re.escape(marker) + ")"
        )
        for atom in atoms:
            if mark.search(atom.spans[0].text):
                return atom
    return atoms[0]


def _lead_in(
    block: Block, number: int, caption: Block | None, row_start: Block | None
) -> tuple[Span, ...]:
    """What a later part of a divided table needs in order to be understood."""
    lead: list[Span] = []
    if block.type is BlockType.TABLE and number > 0:
        text = block_text(block)
        end = text.index("\n", text.index("\n") + 1) + 1
        lead.append(Span(block.id, block.page_number, block.type, 0, end, text[:end], True))
    elif row_start is not None and row_start.id != block.id:
        first = _whole(row_start, repeated=True)
        if len(first.text) <= _MAX_FIRST_ROW_CHARS:
            lead.append(first)
    continued = number > 0 or (row_start is not None and row_start.id != block.id)
    if caption is not None and continued:
        lead.insert(0, _whole(caption, repeated=True))
    return tuple(lead)


def _whole(block: Block, *, repeated: bool = False) -> Span:
    text = block_text(block)
    return Span(block.id, block.page_number, block.type, 0, len(text), text, repeated)


def _glue_captions(
    document: OptimizedDocument,
    atoms: Sequence[_Atom],
    first_atom: dict[str, int],
    options: ChunkingOptions,
) -> None:
    """Keep a caption with its table or figure text, if they are next to each other."""
    for page in document.pages:
        for link in page.captions:
            members = {link.block_id, *link.target_ids}
            places = sorted(first_atom[item] for item in members if item in first_atom)
            if len(places) < 2:
                continue
            group = atoms[places[0] : places[-1] + 1]
            size = sum(atom.size for atom in group)
            if size <= options.max_chars and not any(atom.level for atom in group):
                for atom in group[1:]:
                    atom.glued = True
                group[0].group_size = size
            elif places[1] == places[0] + 1:
                atoms[places[1]].glued = True


# --- Packing ---


def _pack(atoms: Iterable[_Atom], options: ChunkingOptions) -> list[list[_Atom]]:
    groups: list[list[_Atom]] = []
    current: list[_Atom] = []
    for atom in atoms:
        size = sum(item.size for item in current)
        closing = False
        if atom.level:
            closing = size >= options.min_chars
        elif current and size + max(atom.size, atom.group_size) > _limit(
            current[-1], atom, options
        ):
            closing = True
        if closing:
            current = _close(groups, current, atom, options)
        if not current and atom.lead_in:
            atom = replace(atom, spans=[*atom.lead_in, *atom.spans])
        current.append(atom)
    if current:
        groups.append(current)
    return groups


def _limit(previous: _Atom, atom: _Atom, options: ChunkingOptions) -> int:
    before, after = previous.spans[-1], atom.spans[0]
    same_table = before.kind is BlockType.ROWS and after.kind is BlockType.ROWS
    same_sentence = (
        before.kind in _PROSE
        and after.kind in _PROSE
        and not ends_sentence(before.text)
        and after.text[:1].islower()
    )
    together = atom.glued or same_table or same_sentence
    return options.max_chars if together else options.target_chars


def _close(
    groups: list[list[_Atom]], current: list[_Atom], following: _Atom, options: ChunkingOptions
) -> list[_Atom]:
    """Store the current chunk and return the start of the next one."""
    keep = len(current)
    while keep and current[keep - 1].level:
        keep -= 1
    if not keep:
        return current  # only headings so far: they wait for their text
    groups.append(current[:keep])
    carried = current[keep:]
    if not carried and not following.level and following.spans[0].kind in _PROSE:
        carried = _overlap(current[keep - 1], options)
    return carried


def _overlap(last: _Atom, options: ChunkingOptions) -> list[_Atom]:
    span = last.spans[-1]
    if span.kind not in _PROSE:
        return []
    fitting = [s for s in sentence_starts(span.text) if len(span.text) - s <= options.overlap_chars]
    if not fitting or fitting[0] == len(span.text):
        return []
    start = fitting[0]
    tail = span._replace(start=span.start + start, text=span.text[start:])
    return [_Atom([tail], path=last.path)]


def _contents(group: Sequence[_Atom]) -> tuple[tuple[str, ...], tuple[Span, ...], tuple[Span, ...]]:
    body = next((atom for atom in group if not atom.level), group[0])
    notes = {note.block_id: note for atom in group for note in atom.notes}
    return body.path, tuple(s for atom in group for s in atom.spans), tuple(notes.values())
