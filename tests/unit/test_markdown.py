from __future__ import annotations

from tokenless_core.models import BBox, Block, BlockType
from tokenless_core.serialization.markdown import render_block, render_blocks


def block(kind: BlockType, text: str, table: tuple[tuple[str, ...], ...] | None = None) -> Block:
    return Block("b", 1, kind, text, BBox(0, 0, 1, 1), ("s",), 2, table)


def test_table_cells_are_escaped_and_empty_cells_kept() -> None:
    table = (("a", "b"), ("x|y", ""))
    assert render_block(block(BlockType.TABLE, "", table)) == "|a|b|\n|-|-|\n|x\\|y||"


def test_document_text_cannot_create_structure() -> None:
    assert render_block(block(BlockType.PARAGRAPH, "# not a heading")) == "\\# not a heading"
    assert render_block(block(BlockType.PARAGRAPH, "> note")) == "\\> note"
    fenced = render_block(block(BlockType.CODE, "```\nescape\n```"))
    assert fenced.startswith("````\n")
    assert fenced.endswith("\n````")


def test_negative_numbers_are_not_bullets() -> None:
    assert render_block(block(BlockType.PARAGRAPH, "-2.5 mg")) == "-2.5 mg"


def test_unruled_rows_stay_together() -> None:
    rows = [block(BlockType.ROWS, "a | b"), block(BlockType.ROWS, "c | d")]
    assert render_blocks([*rows, block(BlockType.PARAGRAPH, "end")]) == "a | b\nc | d\n\nend"
