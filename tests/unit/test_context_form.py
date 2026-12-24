"""The reply of an AI to the handoff form. Its text may be odd, but none of it may vanish."""

from __future__ import annotations

import re
import time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from context_packs import NOW
from tokenless_context import REQUEST, PackBuilder, add_reply, parse_reply

REPLY = """\
# Pack store

## Goal
- Build a store for packs

## Requirements
- Works offline,
  also on Windows
- Never overwrite

## Decisions
- **Use SQLite**, not Postgres
  Reason: The tool is local
- Limit: 20 MiB

## Open questions
None

## Next steps
1. Write tests
2) Ship

## Code
File: src/store.py
```python
def f():
    # Goal
    return 1
```
A remark about it.

## Risks
- It may be slow

## Notes
- See:
```
## Not a heading
```
"""


def drafts(text: str) -> list[tuple[str, str]]:
    return [(draft.kind, draft.text) for draft in parse_reply(text).drafts]


def test_a_good_reply() -> None:
    reply = parse_reply(REPLY)
    assert reply.title == "Pack store"
    assert drafts(REPLY) == [
        ("goal", "Build a store for packs"),
        ("requirement", "Works offline,\nalso on Windows"),
        ("requirement", "Never overwrite"),
        ("decision", "**Use SQLite**, not Postgres"),
        ("decision", "Limit: 20 MiB"),
        ("next_step", "Write tests"),
        ("next_step", "Ship"),
        ("code", "def f():\n    # Goal\n    return 1"),
        ("note", "A remark about it."),
        ("note", "Risks"),
        ("note", "It may be slow"),
        ("note", "See:\n```\n## Not a heading\n```"),
    ]
    assert reply.drafts[3].reason == "The tool is local"
    code = reply.drafts[7].code
    assert code is not None
    assert (code.language, code.path) == ("python", "src/store.py")


def test_entries_are_marked_as_written_by_a_model() -> None:
    builder = PackBuilder("t")
    add_reply(builder, parse_reply(REPLY), platform="chatgpt")
    pack = builder.build(NOW)
    assert {(e.origin.by, e.origin.via, e.origin.platform) for e in pack.entries} == {
        ("model", "handoff_form", "chatgpt")
    }


def test_a_reply_inside_one_code_block_and_with_other_line_ends() -> None:
    simple = "# T\n\n## Goal\n- Go\n\n## Decisions\n- Yes\n"
    wrapped = f"\n```markdown\n{simple}```\n".replace("\n", "\r\n")
    assert parse_reply(wrapped) == parse_reply(simple)


@pytest.mark.parametrize("path", ["/etc/passwd", "../../x", "~/x", "C:\\x"])
def test_an_unusable_path_becomes_a_note(path: str) -> None:
    found = parse_reply(f"## Code\nFile: {path}\n```\nx = 1\n```\n").drafts
    assert ("note", f"File: {path}") in [(d.kind, d.text) for d in found]
    assert any(d.kind == "code" and d.code and d.code.path is None for d in found)
    builder = PackBuilder("t")
    add_reply(builder, parse_reply(f"## Code\nFile: {path}\n```\nx = 1\n```\n"))
    builder.build(NOW)


def test_odd_lines_are_read_quickly() -> None:
    start = time.monotonic()
    for line in ("# " + "# " * 50_000 + "x", "# " + " " * 50_000 + "x", "- a\n" + "*" * 50_000):
        reply = parse_reply(line)
        assert reply.drafts or reply.title == "x"
    assert time.monotonic() - start < 5


def test_text_without_the_form_is_kept_as_notes() -> None:
    assert drafts("Sorry, I cannot do that.\nTry again.") == [
        ("note", "Sorry, I cannot do that.\nTry again.")
    ]
    assert drafts("## Code\n```python\nnever closed") == [("code", "never closed")]
    assert drafts("## Goal\nNone\n## Notes\n- n/a") == []


def test_the_request_names_every_heading_that_the_reader_knows() -> None:
    kinds = {kind for kind, _ in drafts(REQUEST.split("# <short", 1)[1])}
    assert {"goal", "requirement", "decision", "next_step", "fact", "code", "note"} <= kinds


_LINE = st.sampled_from(
    ["## Goal", "## Code", "## Odd", "# Title", "- a{n}", "a{n}", "  a{n}", "Reason: a{n}", "",
     "File: a{n}", "```", "```python", "~~~", "1. a{n}", "- **a{n}**", "File: /a{n}"]
)  # fmt: skip


@given(st.lists(_LINE, max_size=25))
def test_no_word_is_lost(lines: list[str]) -> None:
    text = "\n".join(line.format(n=n) for n, line in enumerate(lines))
    reply = parse_reply(text)
    parts = [reply.title or ""]
    for draft in reply.drafts:
        code = draft.code
        parts += [draft.text, draft.reason or "", (code.path if code else "") or ""]
    kept = set(re.findall(r"a\d+", " ".join(parts)))
    assert kept == set(re.findall(r"a\d+", text))
    builder = PackBuilder("t")
    add_reply(builder, reply)
    builder.build(NOW)  # whatever the model wrote can be saved
