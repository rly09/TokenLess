"""Replies whose headings lost their "#" when they were copied from a website."""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from context_packs import NOW, TASKS
from tokenless_context import PackBuilder, add_reply, parse_reply

# What ChatGPT's website put on the clipboard in the transfer trial of M2, unchanged.
TRIAL = Path(__file__).parents[1] / "fixtures" / "context" / "chatgpt-reply-without-markers.md"
NAMES = "Goal|Requirements|Decisions|Open questions|Next steps|Facts|Code|Notes"


def drafts(text: str) -> list[tuple[str, str]]:
    return [(draft.kind, draft.text) for draft in parse_reply(text).drafts]


def test_the_reply_of_the_website_trial() -> None:
    text = TRIAL.read_text(encoding="utf-8")
    reply = parse_reply(text)
    assert reply.title == "API Rate Limiter"
    kinds = [draft.kind for draft in reply.drafts]
    assert kinds == (
        ["goal"]
        + ["requirement"] * 4
        + ["decision"] * 4
        + ["open_question"] * 3
        + ["next_step"] * 5
        + ["fact"] * 4
        + ["code"]
        + ["note"] * 3
    )
    # Every bullet is one entry, word for word and in order.
    bullets = re.findall(r"(?m)^[-*] (.*)$", text)
    assert [d.text for d in reply.drafts if d.kind != "code"] == bullets
    reasons = re.findall(r"(?m)^Reason: (.*)$", text)
    assert [d.reason for d in reply.drafts if d.kind == "decision"] == reasons
    code = reply.drafts[21]
    assert code.text == "RATE = 100  # not 1000\ndef allow(tokens):\n\treturn tokens >= 1"
    assert code.code is not None
    assert code.code.path == "src/limit.py"


def test_the_trial_reads_the_same_as_with_markers() -> None:
    text = TRIAL.read_text(encoding="utf-8")
    marked = "# " + re.sub(rf"(?m)^({NAMES})$", r"## \1", text)
    assert marked.count("#") > text.count("#") + 8
    assert parse_reply(text) == parse_reply(marked)


@pytest.mark.parametrize("task", ["code", "bug", "study", "other language"])
def test_whole_tasks_read_the_same_without_markers(task: str) -> None:
    text = TASKS[task][0]
    if task == "study":
        text = text.replace("## ", "\n## ").replace("\n- ", "\n\n- ")
    bare = re.sub(r"(?m)^#{1,2} (?=\w)", "", text)
    assert bare != text
    assert parse_reply(bare) == parse_reply(text)


def test_an_unmarked_reply_inside_one_code_block() -> None:
    simple = "T\nGoal\n- Go\n\nDecisions\n- Yes\n"
    assert parse_reply(f"```\n{simple}```\n") == parse_reply(simple)
    assert parse_reply(simple).title == "T"


@pytest.mark.parametrize("name", ["**Decisions**", "Decisions:", "**Decisions:**", "DECISIONS"])
def test_other_ways_to_write_a_name(name: str) -> None:
    assert drafts(f"Goal\n- a\n\n{name}\n- b") == [("goal", "a"), ("decision", "b")]


def test_only_some_markers_are_missing() -> None:
    text = "# T\n## Goal\n- a\nRequirements\n- b\n## Decisions\n- c\n\nFacts\n\n- d\n"
    assert parse_reply(text).title == "T"
    assert drafts(text) == [("goal", "a"), ("requirement", "b"), ("decision", "c"), ("fact", "d")]


def test_missing_headings_are_not_invented() -> None:
    # The name of the first section is gone, so its entries stay notes.
    assert drafts("- Never log\n- Use SQLite\n\nFacts\n- a\n\nNext steps\n- b") == [
        ("note", "Never log"),
        ("note", "Use SQLite"),
        ("fact", "a"),
        ("next_step", "b"),
    ]
    assert drafts("- Decision: use SQLite\n- We must never log") == [
        ("note", "Decision: use SQLite"),
        ("note", "We must never log"),
    ]


def test_one_name_alone_is_not_enough() -> None:
    assert drafts("My thoughts\n\nRequirements\n- a") == [
        ("note", "My thoughts\n\nRequirements"),
        ("note", "a"),
    ]


@pytest.mark.parametrize(
    "line",
    [
        "Goals are not settled",
        "Decisions we must not repeat:",
        "Code: 1234",
        "notes",
        "  Notes",
        "Next steps?",
        "The facts",
    ],
)
def test_sentences_that_look_like_headings(line: str) -> None:
    found = drafts(f"Goal\n- a\n\nRequirements\n- b\n{line}\n- c")
    assert found == [
        ("goal", "a"),
        ("requirement", f"b\n{line.removeprefix('  ')}"),
        ("requirement", "c"),
    ]


def test_a_name_that_ends_a_sentence() -> None:
    assert drafts("Goal\n- a\n\nRequirements\n- Keep the tests, docs,\nCode\n- c") == [
        ("goal", "a"),
        ("requirement", "Keep the tests, docs,\nCode"),
        ("requirement", "c"),
    ]
    assert drafts("Goal\n- a\n\nRequirements\n- Check the\nFacts\nbefore the release") == [
        ("goal", "a"),
        ("requirement", "Check the\nFacts\nbefore the release"),
    ]


def test_a_reply_with_all_its_markers_is_read_as_before() -> None:
    text = "## Goal\n- a\n\n## Facts\n- b\n\nFacts\n- c\n\nRisks\n- d"
    assert drafts(text) == [
        ("goal", "a"),
        ("fact", "b\n\nFacts"),
        ("fact", "c\n\nRisks"),
        ("fact", "d"),
    ]


def test_duplicate_sections() -> None:
    text = "Goal\n- a\n\nDecisions\n- b\n\nFacts\n- c\n\nDecisions\n- b\n- d"
    assert drafts(text) == [
        ("goal", "a"),
        ("decision", "b"),
        ("fact", "c"),
        ("decision", "b"),
        ("decision", "d"),
    ]


def test_empty_sections() -> None:
    text = "Goal\n- a\nRequirements\nNone\nDecisions\nOpen questions\n\nFacts\n\n- b\n\nNotes\n"
    assert drafts(text) == [("goal", "a"), ("fact", "b")]


def test_sections_of_sentences() -> None:
    text = "T\nGoal\nBuild it.\nIn a week.\n\nFacts\n\nIt is old.\n\nNotes\nNone."
    assert parse_reply(text).title == "T"
    assert drafts(text) == [("goal", "Build it.\nIn a week."), ("fact", "It is old.")]


def test_code_and_text_on_several_lines() -> None:
    text = (
        "Goal\n- Fix `Facts`\n  on two lines\n\n  and a second paragraph\n\n"
        "Requirements\n- Keep this:\n```\nDecisions\n- not a decision\n```\n- `Code`\n\n"
        "Code\nFile: a.md\n~~~markdown\nNotes\n\n- x\n~~~\n\nNotes\n- end"
    )
    found = parse_reply(text).drafts
    assert [(d.kind, d.text) for d in found] == [
        ("goal", "Fix `Facts`\non two lines\n\nand a second paragraph"),
        ("requirement", "Keep this:\n```\nDecisions\n- not a decision\n```"),
        ("requirement", "`Code`"),
        ("code", "Notes\n\n- x"),
        ("note", "end"),
    ]
    assert found[3].code is not None
    assert (found[3].code.language, found[3].code.path) == ("markdown", "a.md")


def test_unknown_headings_do_not_join_the_section_above() -> None:
    text = "Goal\n- a\n\nDecisions\n- b\n\nRisks\n- c\n\nOther ideas:\n\n- d\n\nFacts\n- e"
    assert drafts(text) == [
        ("goal", "a"),
        ("decision", "b"),
        ("note", "Risks"),
        ("note", "c"),
        ("note", "Other ideas:"),
        ("note", "d"),
        ("fact", "e"),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "# Goal\n- a\n# Decisions\n- b.\n### Rejected alternatives\n- Use Postgres\n# Facts\n- c",
        "Goal\n- a\n\nDecisions\n\n* b.\n\nRejected alternatives\n\n* Use Postgres\n\nFacts\n\n* c",
        "Goal\n- a\nDecisions\n- b.\nRejected alternatives\n- Use Postgres\nFacts\n- c",
    ],
)
def test_bullets_below_a_subheading_become_notes(text: str) -> None:
    """They may be the opposite of the section, so no section is safer than a wrong one."""
    assert drafts(text) == [
        ("goal", "a"),
        ("decision", "b."),
        ("note", "Rejected alternatives"),
        ("note", "Use Postgres"),
        ("fact", "c"),
    ]
    assert parse_reply(text).unknown_headings == ("Rejected alternatives",)


@pytest.mark.parametrize("gap", ["\n", "\n\n"])
def test_a_subheading_directly_below_a_section(gap: str) -> None:
    lines = ["Requirements", "- a", "Decisions", "Rejected alternatives", "- Use Postgres"]
    assert drafts(gap.join(lines)) == [
        ("requirement", "a"),
        ("note", "Rejected alternatives"),
        ("note", "Use Postgres"),
    ]


def test_a_goal_with_details_stays_the_goal() -> None:
    assert drafts("Goal\nBuild a limiter\n- per user\n\nFacts\n- b") == [
        ("goal", "Build a limiter"),
        ("goal", "per user"),
        ("fact", "b"),
    ]


def test_text_before_the_form_is_kept() -> None:
    reply = parse_reply("Here is the state of our work:\n\nRate limiter\nGoal\n- a\nFacts\n- b")
    assert reply.title == "Rate limiter"
    assert [d.text for d in reply.drafts] == ["Here is the state of our work:", "a", "b"]
    reply = parse_reply("Here is the state:\nGoal\n- a\nFacts\n- b")
    assert reply.title is None
    assert [d.text for d in reply.drafts] == ["Here is the state:", "a", "b"]


@pytest.mark.parametrize("block", ["```\n```", "```python\n\n```", "~~~\n  \n~~~", "```"])
@pytest.mark.parametrize("path", ["src/a.py", "/etc/a.py"])
def test_a_path_before_an_empty_code_block_is_kept(path: str, block: str) -> None:
    text = f"## Goal\n- a\n## Code\nFile: {path}\n{block}"
    assert drafts(text) == [("goal", "a"), ("note", f"File: {path}")]


def test_many_names_are_read_quickly() -> None:
    start = time.monotonic()
    for text in ("Goal\nFacts\n" * 20_000, "Goal\n- a\nFacts\n" + "\n" * 50_000 + "Risks\n- b"):
        parse_reply(text)
    assert time.monotonic() - start < 5


_LINE = st.sampled_from(
    ["Goal", "Facts", "Decisions:", "**Notes**", "Code", "## Requirements", "# A{n}", "A{n}",
     "a{n}.", "- A{n}", "  a{n}", "Reason: a{n}", "File: a{n}", "", "", "```", "~~~", "None"]
)  # fmt: skip


@given(st.lists(_LINE, max_size=30))
def test_no_word_is_lost_or_moved(lines: list[str]) -> None:
    text = "\n".join(line.format(n=n) for n, line in enumerate(lines))
    reply = parse_reply(text)
    parts = [reply.title or ""]
    for draft in reply.drafts:
        parts += [draft.text, draft.reason or "", (draft.code and draft.code.path) or ""]
    assert sorted(re.findall(r"[aA]\d+", " ".join(parts))) == sorted(re.findall(r"[aA]\d+", text))
    if "File:" not in text and not re.search(r"(?m)^#? ?A\d", text):  # titles and paths move
        assert re.findall(r"[aA]\d+", " ".join(parts)) == re.findall(r"[aA]\d+", text)
    builder = PackBuilder("t")
    add_reply(builder, reply)
    builder.build(NOW)
