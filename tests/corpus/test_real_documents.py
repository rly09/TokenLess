"""The four documents behind the exceptions accepted in ADR-008.

They are downloaded by scripts/fetch_corpus.py and never redistributed, so these tests are
skipped where the files are missing, including in CI.
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from helpers import REPO_ROOT
from tokenless_core import OptimizedDocument, ingest, optimize

CORPUS = REPO_ROOT / ".cache" / "corpus"
VALIDATION = REPO_ROOT / "research" / "validation"


def _load(name: str) -> Any:  # noqa: ANN401
    return json.loads((VALIDATION / name).read_text(encoding="utf-8"))


@cache
def read(name: str) -> OptimizedDocument:
    path: Path = CORPUS / f"{name}.pdf"
    if not path.is_file():
        pytest.skip("corpus not downloaded: scripts/fetch_corpus.py")
    (expected,) = (i["sha256"] for i in _load("corpus.json")["documents"] if i["name"] == name)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        pytest.skip("the publisher changed this file")
    return optimize(ingest(path))


def test_1_bitmap_letters_are_all_reported() -> None:
    result = read("arxiv-2109.03204v4")
    unknown = {
        page.number: page.raw_text.count("\ufffd")
        for page in result.source.pages
        if "\ufffd" in page.raw_text
    }
    assert sum(unknown.values()) <= 473
    assert len(unknown) <= 68
    for page in result.pages:
        assert not page.fell_back
        assert ("UNMAPPED_CHARACTERS" in page.warnings) == (page.number in unknown)
        found = sum(block.text.count("\ufffd") for block in page.blocks)
        assert found == unknown.get(page.number, 0), "same page before and after optimization"


def test_2_differentials_are_whole_words() -> None:
    text = "\n".join(page.raw_text for page in read("arxiv-2405.05394v1").source.pages)
    assert len(re.findall(r"\bd[tz]", text)) >= 7
    assert not re.search(r"\bd [tz]\b", text)


@pytest.mark.parametrize(
    ("name", "minimum"),
    [("nbs-jres-45-255-1950", 18), ("nbs-jres-49-409-1952", 20)],  # PyMuPDF: 15 and 18
)
def test_3_and_4_printed_lines_are_reproduced(name: str, minimum: int) -> None:
    (check,) = (item for item in _load("page_checks.json")["ocr_text"] if item["name"] == name)
    page = read(name).pages[check["page"] - 1]
    text = " ".join(" ".join(block.text for block in page.blocks).split())
    assert sum(line in text for line in check["lines"]) >= minimum
