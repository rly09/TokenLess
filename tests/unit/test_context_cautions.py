"""Warnings about the text that is handed over: nothing in it may be left out of the search."""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from context_packs import MODEL, NOW, USER, sample
from tokenless_context import (
    Code,
    Pack,
    PackBuilder,
    Quote,
    RenderedPack,
    cautions,
    render_pack,
    render_selected,
)
from tokenless_core import EstimatedCounter, TokenBudget

TOKEN = "ghp_" + "a1" * 18
HIDDEN = "\u202e"
COUNTER, LARGE = EstimatedCounter(), TokenBudget(100_000)


def warnings(pack: Pack, result: RenderedPack | None = None) -> list[str]:
    result = result or render_pack(pack, COUNTER, LARGE)
    found = [str(item) for item in cautions(pack, result.left_out, result.text)]
    assert not any(TOKEN in text or HIDDEN in text for text in found)  # the place, never the text
    return found


def one(kind: str = "note", text: str = "x", **more: object) -> Pack:
    builder = PackBuilder("t")
    builder.add_entry(kind, text, USER, **more)  # type: ignore[arg-type]
    return builder.build(NOW)


@pytest.mark.parametrize(
    ("bad", "code", "what"),
    [
        (TOKEN, "POSSIBLE_SECRET", "a GitHub token"),
        (HIDDEN, "HIDDEN_CHARACTERS", "characters that are not visible"),
    ],
)
def test_every_part_of_the_text_has_its_place(bad: str, code: str, what: str) -> None:
    def quoted(section: str = "s", quote: str = "q", title: str = "f.pdf") -> Pack:
        builder = PackBuilder("t")
        source = builder.add_source("document", title)
        evidence = builder.add_evidence(source, [Quote(quote, 1)], [section])
        builder.add_entry("fact", "x", USER, evidence=[evidence])
        return builder.build(NOW)

    says = f"{code}: {{}} seems to contain {what}{{}}."
    path = " in the path of the code"
    for pack, where, part in (
        (one("note", f"a {bad} b"), "e1", ""),
        (one("goal", f"a {bad} b"), "e1", ""),
        (one("requirement", f"first line\nsecond {bad} b"), "e1", ""),
        (one("decision", "x", reason=f"a {bad} b"), "e1", ""),
        (one("code", f"x = 1\n\ty = '{bad}'\n"), "e1", ""),
        (one("code", "x", code=Code("python", f"src/{bad}/f.py")), "e1", path),
        (quoted(section=f"2 {bad}"), "v1", " in the title of a section"),
        (quoted(quote=f"first\n{bad} second"), "v1", ""),
        (quoted(title=f"{bad} .pdf"), "s1", " in its title"),  # twice in the text, one warning
        (replace(one(), title=f"t {bad} t"), "title", ""),
    ):
        text = render_pack(pack, COUNTER, LARGE).text
        assert bad in text
        assert warnings(pack) == [says.format(where, part)]


def test_several_findings_are_all_named() -> None:
    builder = PackBuilder("t")
    builder.add_entry("requirement", "password = hunter2hunter2", USER)
    builder.add_entry("code", f"key = '{TOKEN}'", MODEL, code=Code("python", f"{TOKEN}.py"))
    builder.add_entry("note", f"AKIA{'A' * 16} and {HIDDEN} and {TOKEN}", USER)
    assert warnings(builder.build(NOW)) == [
        "POSSIBLE_SECRET: e1 seems to contain a password.",
        "POSSIBLE_SECRET: e2 seems to contain a GitHub token.",
        "POSSIBLE_SECRET: e2 seems to contain a GitHub token in the path of the code.",
        "POSSIBLE_SECRET: e3 seems to contain an AWS key.",
        "POSSIBLE_SECRET: e3 seems to contain a GitHub token.",
        "HIDDEN_CHARACTERS: e3 seems to contain characters that are not visible.",
    ]


def test_what_is_not_in_the_text_gives_no_warning() -> None:
    builder = PackBuilder("t")
    unused = builder.add_source("file", f"{TOKEN}.txt")
    builder.add_evidence(unused, [Quote("q")], [f"{HIDDEN} far above", "1", "2", "3"])
    builder.add_entry("note", "x", USER, code=Code(path=f"{TOKEN}.py"))  # shown for code only
    builder.add_entry("code", TOKEN, USER)
    pack = builder.build(NOW)
    chosen = render_selected(pack, COUNTER, LARGE, ["e1"])
    assert TOKEN not in chosen.text
    assert warnings(pack, chosen) == []
    # Before a pack is saved, all of it counts.
    assert {item.where for item in cautions(pack)} == {"s1", "v1", "e1", "e2"}


def test_the_finished_text_is_read_as_a_whole() -> None:
    """Also what no part of the pack explains, as after a change of the layout."""
    pack = sample()
    text = render_pack(pack, COUNTER, LARGE).text
    assert cautions(pack, (), text) == []
    for changed, where in (
        (f"{TOKEN}\n{text}", "title"),
        (text.replace("Lunch", f"Lunch {TOKEN}"), "text"),
        (f"{text}\n{TOKEN}", "text"),
    ):
        assert [item.where for item in cautions(pack, (), changed)] == [where]


def test_ordinary_text_gives_no_warning() -> None:
    assert warnings(sample()) == []
    builder = PackBuilder("Räume – عربي (١٢٣), हिन्दी, 日本語 👩‍👩‍👧‍👦")
    source = builder.add_source("document", "password-policy.pdf")
    evidence = builder.add_evidence(
        source, [Quote("A password must have 12 characters.\nTokens expire.", 3)], ["API keys"]
    )
    builder.add_entry("requirement", "Rotate the API key every 90 days", USER, evidence=[evidence])
    builder.add_entry("note", "می‌خواهم, https://example.com/a:b@c, task-1, sk-short", USER)
    builder.add_entry(
        "code",
        "password = input()\ntoken = os.environ['API_KEY']\n",
        MODEL,
        code=Code("python", "src/secrets/api_key.py", "0123456789abcdef0123456789abcdef01234567"),
    )
    assert warnings(builder.build(NOW)) == []


@given(
    st.sampled_from(["text", "reason", "path", "section", "quote", "source", "title"]),
    st.sampled_from([TOKEN, HIDDEN]),
    st.text(
        st.characters(exclude_categories=("Cs", "Cc"), exclude_characters="./\\:"), max_size=20
    ),
)
def test_whatever_is_in_the_text_is_warned_about(place: str, bad: str, around: str) -> None:
    def put(name: str) -> str:
        return f"{around} {bad} {around}" if name == place else "x"

    builder = PackBuilder(put("title"))
    source = builder.add_source("document", put("source"))
    builder.add_evidence(source, [Quote(put("quote"))], [put("section")])
    code = Code("python", put("path"))
    builder.add_entry("code", put("text"), USER, reason=put("reason"), code=code)
    pack = builder.build(NOW)
    result = render_pack(pack, COUNTER, LARGE)
    assert bad in result.text
    code_name = "POSSIBLE_SECRET" if bad == TOKEN else "HIDDEN_CHARACTERS"
    found = cautions(pack, result.left_out, result.text)
    assert code_name in {item.code for item in found}
    assert "text" not in {item.where for item in found}  # each has a place
