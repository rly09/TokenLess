"""The scoring of the retrieval benchmark, and the rules that its questions must follow."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from helpers import REPO_ROOT
from retrieval.metrics import (
    Anchor,
    Question,
    cites_right_page,
    interval,
    load_questions,
    ndcg_at,
    normalize,
    precision_at,
    recall_at,
    reciprocal_rank,
    trigrams,
)

RETRIEVAL = REPO_ROOT / "research" / "retrieval"
QUESTIONS = load_questions(RETRIEVAL / "questions.jsonl")
NONE: frozenset[int] = frozenset()
ONE, TWO = frozenset({0}), frozenset({1})


def test_ranking_metrics() -> None:
    ranked = [NONE, ONE, NONE, TWO]
    assert recall_at(ranked, 2, 1) == 0
    assert recall_at(ranked, 2, 2) == 0.5
    assert recall_at(ranked, 2, 20) == 1
    assert precision_at(ranked, 4) == 0.5
    assert precision_at(ranked, 5) == 0.4  # a short list has no advantage
    assert reciprocal_rank(ranked) == 0.5
    assert reciprocal_rank([NONE]) == 0
    best = 1 + 1 / math.log2(3)
    found = 1 / math.log2(3) + 1 / math.log2(5)
    assert ndcg_at(ranked, 2, 10) == pytest.approx(found / best)
    assert ndcg_at([ONE], 1, 10) == 1
    assert ndcg_at([NONE], 0, 10) == 0


def test_evidence_must_be_on_the_right_page() -> None:
    groups = ((Anchor(2, "70 cents"), Anchor(5, "70 cents")), (Anchor(3, "sub-stance"),))
    question = Question("q", "d", "test", "multi", "?", groups)
    assert question.groups_found({5: normalize("is 70 cents a mile")}) == {0}
    assert question.groups_found({4: normalize("is 70 cents a mile")}) == NONE
    assert question.groups_found({3: normalize("a sub-\nstance")}) == {1}


def test_citation_check() -> None:
    pages = {1: trigrams("the tax is due in april every year"), 2: trigrams("dogs bark at night")}
    assert cites_right_page("The tax is due in April", 1, pages)
    assert not cites_right_page("The tax is due in April", 2, pages)


def test_interval_contains_the_mean() -> None:
    low, high = interval({"a": [1.0, 0.0], "b": [1.0], "c": [0.0]})
    assert 0 <= low <= 0.5 <= high <= 1


def test_questions_follow_the_rules() -> None:
    documents = {
        split: {q.document for q in QUESTIONS if q.split == split}
        for split in ("development", "test")
    }
    assert not documents["development"] & documents["test"]
    assert len({q.id for q in QUESTIONS}) == len(QUESTIONS) == 143
    for question in QUESTIONS:
        assert question.answerable == (question.type != "unanswerable")
        for group in question.evidence:
            assert group
            for anchor in group:
                assert len(anchor.text.split()) < 15  # a pointer, not a copy of the source
                assert normalize(anchor.text)


def test_an_anchor_can_need_the_table_header() -> None:
    anchor = Anchor(1, "1 20.0% 10.0%", ("Year 2.5 5",))
    assert anchor.found({1: normalize("|Year|2.5|5|\n|1|20.0%|10.0%|")})
    assert not anchor.found({1: normalize("|1|20.0%|10.0%|")})  # a value without its column


def test_corrections_only_add_anchors() -> None:
    corrected = load_questions(
        RETRIEVAL / "questions.jsonl", RETRIEVAL / "evidence_corrections.json"
    )
    changed = [new.id for old, new in zip(QUESTIONS, corrected, strict=True) if old != new]
    assert changed == ["irs-p946-04"]
    for old, new in zip(QUESTIONS, corrected, strict=True):
        assert (old.id, old.text, old.split) == (new.id, new.text, new.split)
        for before, after in zip(old.evidence, new.evidence, strict=True):
            assert after[: len(before)] == before


def test_a_correction_for_an_unknown_question_fails(tmp_path: Path) -> None:
    path = tmp_path / "corrections.json"
    path.write_text(json.dumps({"no-such-question": []}))
    with pytest.raises(ValueError, match="no-such-question"):
        load_questions(RETRIEVAL / "questions.jsonl", path)


def test_new_unanswerable_questions_use_only_development_documents() -> None:
    lines = (RETRIEVAL / "unanswerable_development.jsonl").read_text().splitlines()
    development = {q.document for q in QUESTIONS if q.split == "development"}
    assert len(lines) == 30
    assert {json.loads(line)["document"] for line in lines} <= development
