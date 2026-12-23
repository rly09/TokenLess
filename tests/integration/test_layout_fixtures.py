"""Columns, notes and captions on synthetic pages whose exact content is known.

Update goldens with TOKENLESS_UPDATE_GOLDEN=1.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any

import pytest

from helpers import GOLDEN, REPO_ROOT
from layout.checks import tight
from layout.fixtures import FIXTURES as GENERATORS
from tokenless_core import OptimizedDocument, ingest, optimize, to_markdown
from tokenless_core.models import BlockType, OptimizedPage

LAYOUT = REPO_ROOT / "tests" / "fixtures" / "layout"
NAMES = sorted(GENERATORS)
WITH_NOTES = ["rotated_columns", "three_column_paper"]
WITH_CAPTIONS = [
    "captioned_tables",
    "column_beside_float",
    "mixed_columns",
    "several_figures",
    "three_column_paper",
]


@pytest.fixture(scope="module")
def results() -> dict[str, OptimizedDocument]:
    return {name: optimize(ingest(LAYOUT / f"{name}.pdf")) for name in NAMES}


def pages(
    results: dict[str, OptimizedDocument], name: str
) -> list[tuple[dict[str, Any], OptimizedPage]]:
    truth = json.loads((LAYOUT / f"{name}.truth.json").read_text(encoding="utf-8"))["pages"]
    return list(zip(truth, results[name].pages, strict=True))


def texts(page: OptimizedPage) -> dict[str, str]:
    return {block.id: tight(block.text) for block in page.blocks}


def test_corpus_is_complete() -> None:
    assert sorted(path.stem for path in LAYOUT.glob("*.pdf")) == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_golden_markdown_and_unchanged_original(
    name: str, results: dict[str, OptimizedDocument]
) -> None:
    path = LAYOUT / f"{name}.pdf"
    manifest = json.loads((LAYOUT / "manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest[name]["sha256"]
    markdown = to_markdown(results[name])
    assert markdown == to_markdown(optimize(results[name].source)), "output must be deterministic"
    golden = GOLDEN / f"layout_{name}.md"
    if os.environ.get("TOKENLESS_UPDATE_GOLDEN") == "1":
        golden.write_text(markdown, encoding="utf-8", newline="\n")
    assert markdown == golden.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", NAMES)
def test_text_is_in_reading_order(name: str, results: dict[str, OptimizedDocument]) -> None:
    for truth, page in pages(results, name):
        everything = "".join(texts(page).values())
        position = 0
        for text in truth["text"]:
            found = everything.find(tight(text), position)
            assert found >= 0, f"missing, broken up or out of order: {text[:40]}"
            position = found + len(tight(text))


@pytest.mark.parametrize("name", [name for name in NAMES if name != "uncertain_columns"])
def test_every_paragraph_is_one_block(name: str, results: dict[str, OptimizedDocument]) -> None:
    for truth, page in pages(results, name):
        found = set(texts(page).values())
        assert [text for text in truth["text"] if tight(text) not in found] == []


@pytest.mark.parametrize("name", NAMES)
def test_nothing_is_lost_and_sources_are_used_once(
    name: str, results: dict[str, OptimizedDocument]
) -> None:
    result = results[name]
    assert not any(page.fell_back for page in result.pages)
    for source, page in zip(result.source.pages, result.pages, strict=True):
        known = {line.id for block in source.blocks for line in block.lines}
        known |= {block.id for block in source.blocks if block.table is not None}
        used = [item for block in page.blocks for item in block.source_ids]
        assert sorted(used) == sorted(known)
        assert all(block.page_number == page.number for block in page.blocks)


@pytest.mark.parametrize("name", WITH_NOTES)
def test_notes_are_separate_and_linked(name: str, results: dict[str, OptimizedDocument]) -> None:
    for truth, page in pages(results, name):
        text = texts(page)
        assert [link.marker for link in page.footnotes] == [n["marker"] for n in truth["footnotes"]]
        for note, link in zip(truth["footnotes"], page.footnotes, strict=True):
            assert text[link.block_id] == note["marker"] + tight(note["text"])
            assert len(link.reference_ids) == 1
            assert tight(note["reference"]) + note["marker"] in text[link.reference_ids[0]]
        typed = {block.id for block in page.blocks if block.type is BlockType.FOOTNOTE}
        assert typed == {link.block_id for link in page.footnotes}


@pytest.mark.parametrize("name", WITH_CAPTIONS)
def test_captions_name_their_targets(name: str, results: dict[str, OptimizedDocument]) -> None:
    for truth, page in pages(results, name):
        text = texts(page)
        assert sorted(link.label for link in page.captions) == sorted(
            caption["label"] for caption in truth["captions"]
        ), "sentences that begin with a label are no captions"
        links = {link.label: link for link in page.captions}
        for caption in truth["captions"]:
            link = links[caption["label"]]
            assert text[link.block_id] == tight(caption["text"])
            assert sum(tight(caption["text"]) in value for value in text.values()) == 1
            if caption["cell"]:
                assert any(tight(caption["cell"]) in text[target] for target in link.target_ids)
            else:
                assert link.target_bbox == pytest.approx(caption["box"], abs=2)


@pytest.mark.parametrize("name", ["uncertain_columns"])
def test_uncertain_pages_have_no_links(name: str, results: dict[str, OptimizedDocument]) -> None:
    for _, page in pages(results, name):
        assert page.footnotes == ()
        assert page.captions == ()
