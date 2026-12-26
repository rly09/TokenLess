"""Text from what a person selected, and search across packs."""

from __future__ import annotations

import time
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from context_packs import MODEL, NOW, TASKS, USER, sample
from tokenless_context import (
    KINDS,
    Pack,
    PackBuilder,
    PackError,
    PackIndex,
    Quote,
    RenderedPack,
    add_reply,
    cautions,
    parse_reply,
    render_pack,
    render_selected,
)
from tokenless_core import EstimatedCounter, Status, TokenBudget

COUNTER = EstimatedCounter()
LARGE = TokenBudget(100_000)
BY_SPACE = "Left out, because the space was limited: "
BY_USER = "Left out by the user: "


def everything(pack: Pack) -> tuple[list[str], list[str]]:
    entries = [entry.id for entry in pack.entries if entry.status != "superseded"]
    return entries, [item.id for item in pack.evidence]


def task(name: str) -> Pack:
    builder = PackBuilder(name)
    add_reply(builder, parse_reply(TASKS[name][0]), platform="chatgpt")
    return builder.build(NOW)


@pytest.mark.parametrize("pack", [sample(), *map(task, TASKS)], ids=["sample", *TASKS])
def test_selecting_everything_is_the_same_as_before(pack: Pack) -> None:
    for tokens in range(100, 900, 13):
        budget = TokenBudget(tokens)
        assert render_selected(pack, COUNTER, budget, *everything(pack)) == render_pack(
            pack, COUNTER, budget
        )


@pytest.mark.parametrize("pack", [sample(), *map(task, TASKS)], ids=["sample", *TASKS])
def test_a_selection_is_the_text_that_a_budget_gives_for_the_same_parts(pack: Pack) -> None:
    """The present renderer leaves parts out for a budget. Leaving out the same parts by hand gives
    the same order, sources and marks. Only the reason differs."""
    compared = 0
    for tokens in range(200, 460):
        old = render_pack(pack, COUNTER, TokenBudget(tokens))
        if old.status is not Status.PARTIAL:
            continue
        out = {(item.kind == "evidence", item.id) for item in old.left_out}
        entries, evidence = everything(pack)
        new = render_selected(
            pack,
            COUNTER,
            LARGE,
            [name for name in entries if (False, name) not in out],
            [name for name in evidence if (True, name) not in out],
        )
        assert new.status is Status.OK
        assert new.text == old.text.replace(BY_SPACE, BY_USER)
        compared += 1
    assert compared or pack.title in ("contract", "other language")  # they fit or do not


def test_what_was_not_selected_is_named_apart_from_what_did_not_fit() -> None:
    builder = PackBuilder("t")
    builder.add_entry("goal", "Ship it", USER)
    kept = builder.add_entry("fact", "Short", USER)
    long = builder.add_entry("fact", "Long " + "x" * 3000, USER)
    builder.add_entry("note", "Not wanted", USER)
    result = render_selected(builder.build(NOW), COUNTER, TokenBudget(400), [kept, long])
    assert result.status is Status.PARTIAL
    assert f"{BY_SPACE}1 fact." in result.text
    assert f"{BY_USER}1 note." in result.text
    assert [(item.id, item.reason) for item in result.left_out] == [
        ("e3", "budget"),
        ("e4", "user"),
    ]
    assert "Not wanted" not in result.text


def test_required_entries_need_no_selection() -> None:
    result = render_selected(sample(), COUNTER, LARGE, [])
    assert result.status is Status.OK
    for text in (
        "Design the pack store",
        "No field may be removed\n  Evidence: contract.pdf, p. 4",
    ):
        assert text in result.text
    assert "Lunch" not in result.text
    small = render_selected(sample(), COUNTER, TokenBudget(100), [])
    assert small.status is Status.BUDGET_INSUFFICIENT
    assert small.text == ""
    assert small.budget_needed
    enough = render_selected(sample(), COUNTER, TokenBudget(small.budget_needed), [])
    assert enough.status is Status.OK


@pytest.mark.parametrize("name", ["e99", "e3", "", "v1"])  # e3 is superseded, v1 is evidence
def test_an_unknown_selection_is_an_error(name: str) -> None:
    with pytest.raises(PackError):
        render_selected(sample(), COUNTER, LARGE, [name])
    with pytest.raises(PackError):
        render_selected(sample(), COUNTER, LARGE, [], ["e1"])


@settings(deadline=None, max_examples=100)
@given(
    st.lists(
        st.tuples(st.sampled_from(KINDS), st.integers(1, 300), st.booleans()),
        min_size=1,
        max_size=12,
    ),
    st.integers(50, 1500),
)
def test_every_part_is_there_or_named_with_its_reason(
    parts: list[tuple[str, int, bool]], tokens: int
) -> None:
    builder = PackBuilder("t")
    chosen = []
    for n, (kind, size, wanted) in enumerate(parts):
        name = builder.add_entry(kind, f"w{n}. " + "x" * size, USER)
        if wanted:
            chosen.append(name)
    pack, budget = builder.build(NOW), TokenBudget(tokens)
    result: RenderedPack = render_selected(pack, COUNTER, budget, chosen)
    reasons = {item.id: item.reason for item in result.left_out}
    for entry in pack.entries:
        assert (entry.text in result.text) != (entry.id in reasons)
        required = entry.kind in ("goal", "requirement", "decision")
        if entry.id not in chosen and not required:
            assert reasons[entry.id] == "user"
        elif entry.id in reasons:
            assert reasons[entry.id] == "budget"
    if result.text:
        assert result.tokens <= budget.available(COUNTER.count_type)


def test_cautions_only_about_what_is_in_the_text() -> None:
    builder = PackBuilder("t")
    builder.add_entry("note", "sk-" + "a" * 24, USER)
    builder.add_entry("note", "AKIA" + "A" * 16, USER)
    source = builder.add_source("file", "x")
    builder.add_evidence(source, [Quote("ghp_" + "a" * 36)])
    pack = builder.build(NOW)
    assert [item.where for item in cautions(pack)] == ["e1", "e2", "v1"]
    result = render_selected(pack, COUNTER, LARGE, ["e2"])
    assert [item.where for item in cautions(pack, result.left_out)] == ["e2"]


# --- Search across packs ---


def packs() -> list[Pack]:
    return [sample(), *map(task, TASKS)]


def found(question: str, limit: int = 20) -> list[tuple[int, str]]:
    return [(hit.pack, hit.id) for hit in PackIndex(packs()).search(question, limit)]


def test_search_finds_the_right_pack_and_entry() -> None:
    names = ["sample", *TASKS]
    best = PackIndex(packs()).search("when does the lease end")[0]
    assert names[best.pack] == "contract"
    assert "End the lease" in best.text
    best = PackIndex(packs()).search("limiting requests per user")[0]  # other word forms
    assert names[best.pack] == "code"
    assert best.kind == "goal"


def test_search_finds_reasons_paths_sources_titles_and_old_decisions() -> None:
    assert found("local")[0] == (0, "e4")  # in the reason
    assert (0, "e6") in found("src/f.py")
    assert (0, "v1") in found("contract.pdf")
    index = PackIndex(packs())
    assert {hit.kind for hit in index.search("Überblick")} == {"title"}
    assert {hit.status for hit in index.search("postgres")} == {"active", "superseded"}


def test_search_finds_the_start_of_a_word_and_other_languages() -> None:
    assert found("landl") == found("landlord")
    assert found("毎時更新")
    assert found("U\u0308berbl") == [(0, "")]  # the other way to write the same letter


def test_ranked_hits_come_first_and_nothing_comes_twice() -> None:
    builder = PackBuilder("t")
    builder.add_entry("note", "taxation", USER)
    builder.add_entry("note", "The tax is due", USER)
    index = PackIndex([builder.build(NOW)])
    assert [hit.id for hit in index.search("tax")] == ["e2", "e1"]
    assert [hit.id for hit in index.search("tax", 1)] == ["e2"]


@pytest.mark.parametrize("question", ["", "  \n", '""', "zzz", "\0"])
def test_a_search_without_a_match(question: str) -> None:
    assert found(question) == []
    assert PackIndex([]).search("tax") == []


def test_the_same_pack_twice_keeps_its_place() -> None:
    first = sample()
    second = replace(first, id=first.id[:-1] + ("0" if first.id[-1] != "0" else "1"))
    assert [hit.pack for hit in PackIndex([first, second]).search("notice period")] == [0, 1]


def test_hostile_text_does_not_stop_the_search() -> None:
    builder = PackBuilder("t")
    builder.add_entry("note", "aa://b:" + "x" * 900_000, MODEL)
    builder.add_entry("note", "The tax is due in April", USER)
    start = time.monotonic()
    index = PackIndex([builder.build(NOW)])
    assert index.search("tax " + "y" * 900)[0].id == "e2"
    assert time.monotonic() - start < 10
