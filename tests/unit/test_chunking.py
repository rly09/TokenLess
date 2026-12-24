from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from helpers import FIXTURES, REPO_ROOT, document
from tokenless_core import ChunkingOptions, ingest, optimize
from tokenless_core.chunking import Chunk, chunk_document
from tokenless_core.chunking.chunker import block_text
from tokenless_core.chunking.sentences import divide, ends_sentence, sentence_starts
from tokenless_core.models import (
    BBox,
    Block,
    BlockType,
    CaptionLink,
    FootnoteLink,
    OptimizedDocument,
    OptimizedPage,
)

BOX = BBox(0, 0, 1, 1)
SMALL = ChunkingOptions(target_chars=200, max_chars=400, min_chars=40, overlap_chars=80)
LAYOUT = REPO_ROOT / "tests" / "fixtures" / "layout"


def block(
    name: str,
    text: str,
    kind: BlockType = BlockType.PARAGRAPH,
    page: int = 1,
    level: int = 0,
    table: tuple[tuple[str, ...], ...] | None = None,
) -> Block:
    return Block(name, page, kind, text, BOX, (), level, table)


def optimized(*pages: OptimizedPage) -> OptimizedDocument:
    return OptimizedDocument(document(), pages, (), (), "test", "test")


def single(*blocks: Block, footnotes: tuple[FootnoteLink, ...] = ()) -> OptimizedDocument:
    return optimized(OptimizedPage(1, blocks, (), footnotes))


def covered(chunks: tuple[Chunk, ...], block_id: str, length: int) -> bool:
    seen = [False] * length
    for chunk in chunks:
        for span in (*chunk.spans, *chunk.notes):
            if span.block_id == block_id:
                seen[span.start : span.end] = [True] * (span.end - span.start)
    return all(seen)


WORDS = st.lists(st.sampled_from(["Alpha", "beta.", "Gamma", "3.5", "end!", "x" * 90]), min_size=1)
BLOCKS = st.lists(
    st.tuples(
        st.sampled_from([BlockType.PARAGRAPH, BlockType.HEADING, BlockType.LIST, BlockType.ROWS]),
        WORDS.map(" ".join),
    ),
    max_size=12,
)


@settings(max_examples=150, deadline=None)
@given(BLOCKS)
def test_no_character_is_lost(content: list[tuple[BlockType, str]]) -> None:
    blocks = [
        block(f"b{n}", text, kind, level=2 if kind is BlockType.HEADING else 0)
        for n, (kind, text) in enumerate(content)
    ]
    chunks = chunk_document(single(*blocks), SMALL)
    assert [chunk.order for chunk in chunks] == list(range(len(chunks)))
    for item in blocks:
        text = block_text(item)
        assert covered(chunks, item.id, len(text))
        for chunk in chunks:
            for span in chunk.spans:
                if span.block_id == item.id:
                    assert span.text == text[span.start : span.end]


@pytest.mark.parametrize(
    "path", sorted([*FIXTURES.glob("*.pdf"), *LAYOUT.glob("*.pdf")]), ids=lambda path: path.stem
)
def test_fixtures_are_covered_with_page_numbers(path: Path) -> None:
    result = optimize(ingest(path))
    chunks = chunk_document(result)
    for page in result.pages:
        for item in page.blocks:
            assert covered(chunks, item.id, len(block_text(item)))
            spans = [s for c in chunks for s in (*c.spans, *c.notes) if s.block_id == item.id]
            assert {span.page_number for span in spans} == {page.number}


def test_sections_start_chunks_and_name_them() -> None:
    chunks = chunk_document(
        single(
            block("h1", "Report", BlockType.HEADING, level=1),
            block("p1", "First words. " * 8),
            block("h2", "Costs", BlockType.HEADING, level=2),
            block("p2", "Second words. " * 8),
            block("h3", "Risks", BlockType.HEADING, level=2),
            block("p3", "Third words. " * 8),
        ),
        SMALL,
    )
    assert [chunk.heading_path for chunk in chunks] == [
        ("Report",),
        ("Report", "Costs"),
        ("Report", "Risks"),
    ]
    assert "Report" in chunks[1].search_text  # searchable, although it is not in the text
    assert "Report" not in chunks[1].text


def test_a_heading_never_ends_a_chunk() -> None:
    chunks = chunk_document(
        single(
            block("p1", "Some words. " * 12),
            block("h", "Results", BlockType.HEADING, level=1),
            block("p2", "More words. " * 30),
        ),
        SMALL,
    )
    for chunk in chunks:
        assert chunk.spans[-1].kind is not BlockType.HEADING


def test_running_titles_are_not_sections() -> None:
    pages = [
        OptimizedPage(
            n,
            (
                block(f"h{n}", f"{n} Annual Report of 2025", BlockType.HEADING, n, 1),
                block(f"p{n}", "Words. " * 60, page=n),
            ),
            (),
        )
        for n in range(1, 7)
    ]
    chunks = chunk_document(optimized(*pages), SMALL)
    assert {chunk.heading_path for chunk in chunks} == {()}
    assert any("3 Annual Report of 2025" in chunk.text for chunk in chunks)  # kept as text


def test_long_paragraphs_break_between_sentences_and_overlap() -> None:
    sentences = [f"Sentence number {n} has some words in it." for n in range(40)]
    chunks = chunk_document(single(block("p", " ".join(sentences))), SMALL)
    assert len(chunks) > 3
    for before, after in pairwise(chunks):
        assert before.text.rstrip().endswith(".")
        assert after.text.startswith("Sentence number")
        overlap = before.spans[-1].end - after.spans[0].start
        assert 0 < overlap <= SMALL.overlap_chars
    assert max(len(chunk.text) for chunk in chunks) <= SMALL.max_chars
    without = ChunkingOptions(target_chars=200, max_chars=400, min_chars=40, overlap_chars=0)
    plain = chunk_document(single(block("p", " ".join(sentences))), without)
    assert "".join(chunk.text for chunk in plain) == " ".join(sentences)


def test_a_sentence_across_blocks_stays_together() -> None:
    first = "The method was applied to every sample, " + "and " * 38 + "it did not"
    second = "change the outcome of the experiment."
    chunks = chunk_document(single(block("a", first), block("b", second, page=1)), SMALL)
    assert any("it did not\n\nchange" in chunk.text for chunk in chunks)


def test_table_rows_stay_whole_and_repeat_their_header() -> None:
    table = (("Year", "Amount"), *((str(1990 + n), f"{n} million") for n in range(60)))
    caption = block("c", "Table 1. Amounts by year.", BlockType.CAPTION)
    body = block("t", "", BlockType.TABLE, table=table)
    link = CaptionLink("Table 1", "table", "c", BOX, ("t",))
    page = OptimizedPage(1, (caption, body), (), captions=(link,))
    chunks = chunk_document(optimized(page), SMALL)
    assert len(chunks) > 2
    for chunk in chunks:
        assert "Table 1. Amounts by year." in chunk.text
        assert "|Year|Amount|" in chunk.text
        rows = [row for row in chunk.text.split("\n")[2:] if row]
        assert all(row.startswith("|") and row.endswith("|") for row in rows)
    assert covered(chunks, "t", len(block_text(body)))
    assert not chunks[0].spans[-1].repeated
    assert [span.repeated for span in chunks[1].spans] == [True, True, False]


def test_footnotes_travel_with_their_reference() -> None:
    link = FootnoteLink("1", "n", ("p1",), ())
    chunks = chunk_document(
        single(
            block("p1", "A claim^1 with a note. " * 8),
            block("p2", "Other words. " * 20),
            block("n", "1 Only in some years.", BlockType.FOOTNOTE),
            footnotes=(link,),
        ),
        SMALL,
    )
    holders = [c for c in chunks if any(note.block_id == "n" for note in c.notes)]
    assert holders == [chunks[0]]
    assert "Only in some years" in chunks[0].search_text


def test_an_unreferenced_note_stays_in_the_text() -> None:
    link = FootnoteLink("1", "n", (), ())
    note = block("n", "1 No reference was found.", BlockType.FOOTNOTE)
    chunks = chunk_document(single(block("p", "Words."), note, footnotes=(link,)), SMALL)
    assert "No reference was found" in chunks[0].text


def test_an_empty_document_has_no_chunks() -> None:
    assert chunk_document(optimized()) == ()


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("One. Two. Three.", 3),
        ("See Fig. 3 and Sec. 4 for this.", 1),
        ("Dr. Smith et al. Found it.", 1),
        ("It rose 3.5 percent. Then it fell.", 2),
        ("Is it? Yes! (Really.) No.", 4),
        ("ends here.^{12} Next one.", 2),
        ("", 1),
    ],
)
def test_sentence_starts(text: str, count: int) -> None:
    assert len(sentence_starts(text)) == count


def test_ends_sentence() -> None:
    assert ends_sentence('He said "no."')
    assert ends_sentence("as shown.^12")
    assert not ends_sentence("which did not")


def test_text_without_spaces_is_still_divided() -> None:
    ranges = divide("x" * 1000, [0], 200, 400)
    assert ranges[0][0] == 0
    assert ranges[-1][1] == 1000
    assert all(a[1] == b[0] for a, b in pairwise(ranges))
    assert max(end - start for start, end in ranges) <= 400
