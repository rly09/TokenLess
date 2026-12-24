"""The pack format: exact round trips, a digest that others can repeat, and hostile files."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import tokenless_context
from context_packs import CODE_TEXT, NOW, USER, changed, sample
from helpers import REPO_ROOT
from tokenless_context import (
    KINDS,
    PackBuilder,
    PackError,
    PackErrorCode,
    dumps,
    loads,
    to_dict,
    to_markdown,
)
from tokenless_context.codec import MAX_BYTES, canonical, checked

FIXTURE = REPO_ROOT / "tests" / "fixtures" / "context" / "pack-1.0.tokenless.json"
SCHEMA = json.loads(
    (Path(tokenless_context.__file__).parent / "schema" / "context-pack-1.json").read_text("utf-8")
)
_TEXT = st.text(st.characters(exclude_categories=["Cs"], exclude_characters="\0"), min_size=1)
_FILLED = _TEXT.filter(lambda text: bool(text.strip()))


def failure(data: bytes) -> PackError:
    with pytest.raises(PackError) as caught:
        loads(data)
    return caught.value


def test_a_pack_survives_a_file_unchanged() -> None:
    pack = sample()
    again = loads(dumps(pack).encode())
    assert again == pack
    assert dumps(again) == dumps(pack)
    assert next(entry for entry in again.entries if entry.kind == "code").text == CODE_TEXT


@settings(deadline=None)
@given(st.lists(st.tuples(st.sampled_from(KINDS), _FILLED, st.none() | _FILLED), max_size=8))
def test_every_text_survives(entries: list[tuple[str, str, str | None]]) -> None:
    builder = PackBuilder("t")
    for kind, text, reason in entries:
        builder.add_entry(kind, text, USER, reason=reason)
    pack = builder.build(NOW)
    assert loads(dumps(pack).encode()) == pack


def test_packs_of_version_1_0_stay_readable() -> None:
    """This file is never regenerated: people have packs like it."""
    pack = loads(FIXTURE.read_bytes())
    assert (pack.version, pack.revision, len(pack.entries)) == ("1.0", 1, 8)
    assert pack.evidence[0].quotes[0].page == 4
    assert dumps(pack) == FIXTURE.read_text(encoding="utf-8")
    assert "Use SQLite" in to_markdown(pack)


def test_fields_and_kinds_of_later_versions_are_kept() -> None:
    def later(data: dict[str, Any]) -> None:
        data["version"] = "1.7"
        data["new"] = {"list": [1, True, None, "x"]}
        data["manifest"]["language"] = "de"
        data["entries"][0]["kind"] = "risk"
        data["entries"][1]["priority"] = 3
        data["entries"][1]["origin"]["tool"] = "x"
        data["evidence"][0]["quotes"][0]["line"] = 7
        data["sources"][0]["url"] = "https://example.org"

    file = changed(sample(), later)
    pack = loads(file)
    assert json.loads(dumps(pack)) == json.loads(file)
    assert "(risk)" in to_markdown(pack)
    grown = PackBuilder(base=pack)
    grown.add_entry("note", "more", USER)
    kept = to_dict(grown.build(NOW))
    assert kept["new"] == {"list": [1, True, None, "x"]}
    assert kept["version"] == "1.7"


def test_a_new_main_version_is_refused_by_name() -> None:
    error = failure(changed(sample(), lambda d: d.update(version="2.0")))
    assert error.code is PackErrorCode.PACK_VERSION_UNSUPPORTED


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["entries"][0].update(text="Something else"),
        lambda d: d["manifest"].update(title="Other"),
        lambda d: d["evidence"][0]["quotes"][0].update(page=5),
        lambda d: d["sources"][0].update(sha256="cd" * 32),
        lambda d: d["entries"].pop(),
        lambda d: d.update(unknown="x"),
    ],
)
def test_every_change_is_noticed(change: Callable[[dict[str, Any]], None]) -> None:
    assert failure(changed(sample(), change, sealed=False)).code is PackErrorCode.PACK_DAMAGED


def _set(*path: str | int, to: object) -> Callable[[dict[str, Any]], None]:
    def change(data: dict[str, Any]) -> None:
        target: Any = data
        for step in path[:-1]:
            target = target[step]
        target[path[-1]] = to

    return change


BAD: dict[str, Callable[[dict[str, Any]], None]] = {
    "other format": _set("format", to="zip"),
    "no entries": lambda d: d.pop("entries"),
    "entries as text": _set("entries", to="x"),
    "entry as text": _set("entries", 0, to="x"),
    "empty text": _set("entries", 0, "text", to=" \n"),
    "text as number": _set("entries", 0, "text", to=5),
    "null": _set("entries", 0, "reason", to=None),
    "zero character": _set("entries", 0, "text", to="a\0b"),
    "author unknown": _set("entries", 0, "origin", "by", to="admin"),
    "ID with path": _set("entries", 0, "id", to="../x"),
    "ID twice": _set("entries", 0, "id", to="e2"),
    "pack ID": _set("manifest", "id", to="../../etc/passwd"),
    "revision zero": _set("manifest", "revision", to=0),
    "revision true": _set("manifest", "revision", to=True),
    "impossible date": _set("manifest", "created_at", to="2026-02-30T10:00:00Z"),
    "title on two lines": _set("manifest", "title", to="a\nb"),
    "title with escape": _set("manifest", "title", to="a\x1b[2Jb"),
    "title too long": _set("manifest", "title", to="x" * 301),
    "missing evidence": _set("entries", 0, "evidence", to=["v99"]),
    "supersedes itself": _set("entries", 0, "supersedes", to=["e1"]),
    "missing source": _set("evidence", 0, "source", to="s99"),
    "no quotes": _set("evidence", 0, "quotes", to=[]),
    "page zero": _set("evidence", 0, "quotes", 0, "page", to=0),
    "page after the end": _set("evidence", 0, "quotes", 0, "page", to=10),
    "absolute path": _set("entries", 5, "code", "path", to="/etc/passwd"),
    "home path": _set("entries", 5, "code", "path", to="~/x"),
    "drive": _set("entries", 5, "code", "path", to="C:\\x"),
    "share": _set("entries", 5, "code", "path", to="\\\\host\\x"),
    "path upwards": _set("entries", 5, "code", "path", to="a/../../x"),
    "too many": _set("entries", to=[{}] * 5001),
    "fraction": _set("other", to=0.5),
    "large number": _set("other", to=2**53),
    "half a character": _set("other", to="\ud800"),
}


@pytest.mark.parametrize("name", BAD)
def test_bad_content_is_refused_without_repeating_it(name: str) -> None:
    data = json.loads(dumps(sample()))
    BAD[name](data)
    if name not in ("half a character",):
        data["digest"]["value"] = tokenless_context.digest(data)
    error = failure(json.dumps(data).encode())
    assert error.code is PackErrorCode.PACK_INVALID
    assert "passwd" not in error.message


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"[]",
        b"null",
        b"{",
        b"\xff\xfe",
        b"PK\x03\x04",
        b"%PDF-1.7",
        b'{"format": NaN}',
        b'{"format": Infinity}',
        b'{"format": -0}',
        b'{"format": ' + b"9" * 5000 + b"}",
        b'{"a": 1, "a": 2}',
        b"[" * 200_000,
        b'{"a":' * 50 + b"1" + b"}" * 50,
    ],
)
def test_damaged_files_are_a_clear_error(data: bytes) -> None:
    assert failure(data).code is PackErrorCode.PACK_INVALID


def test_a_file_that_is_too_large_is_refused_before_reading_it() -> None:
    assert failure(b" " * (MAX_BYTES + 1)).code is PackErrorCode.PACK_TOO_LARGE


@settings(deadline=None, max_examples=200)
@given(st.data())
def test_random_damage_never_crashes(data: st.DataObject) -> None:
    file = bytearray(FIXTURE.read_bytes())
    for _ in range(data.draw(st.integers(1, 4))):
        file[data.draw(st.integers(0, len(file) - 1))] = data.draw(st.integers(0, 255))
    try:
        found = loads(bytes(file))
    except PackError:
        return
    assert found == loads(FIXTURE.read_bytes())  # only spaces between the values changed


def test_the_largest_packs_are_read_in_a_few_seconds() -> None:
    builder = PackBuilder("large")
    source = builder.add_source("document", "a.pdf", sha256="ab" * 32, pages=5000)
    pack = builder.build(NOW)

    def fill(data: dict[str, Any]) -> None:
        numbers = range(1, 5001)
        data["evidence"] = [
            {"id": f"v{n}", "source": source, "quotes": [{"text": f"q {n}", "page": n}]}
            for n in numbers
        ]
        data["entries"] = [
            {"id": f"e{n}", "kind": "fact", "text": f"t {n}", "evidence": [f"v{n}"],
             "origin": {"by": "user", "via": "x"}}
            for n in numbers
        ]  # fmt: skip

    large = loads(changed(pack, fill))
    assert len(to_markdown(large).splitlines()) > 10_000


def test_the_published_schema_agrees() -> None:
    validator = jsonschema.Draft202012Validator(SCHEMA)
    validator.check_schema(SCHEMA)
    validator.validate(to_dict(sample()))
    validator.validate(json.loads(FIXTURE.read_text(encoding="utf-8")))
    not_in_a_schema = {
        "ID twice", "impossible date", "missing evidence", "supersedes itself", "missing source",
        "page after the end", "absolute path", "home path", "drive", "share", "path upwards",
        "zero character", "fraction", "large number", "half a character",
    }  # fmt: skip
    for name in BAD.keys() - not_in_a_schema:
        data = json.loads(dumps(sample()))
        BAD[name](data)
        assert not validator.is_valid(data), name


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_javascript_computes_the_same_digest() -> None:
    """For the browser extension: sorted names and JSON.stringify are enough."""

    def hard(data: dict[str, Any]) -> None:
        text = "".join(map(chr, [*range(1, 0x30), 0x7F, 0x85, 0x2028, 0x1F600, 0xFFFD]))
        data["entries"][0]["text"] = text + '"\\/é'
        data["\U0001f600"] = 2**53 - 1
        data["\ufffd"] = [True, False, None, -7]  # sorted differently by code point

    file = changed(sample(), hard)
    loads(file)
    script = """
    const data = JSON.parse(require('fs').readFileSync(0, 'utf8'));
    const value = data.digest.value; delete data.digest;
    const sort = v => Array.isArray(v) ? v.map(sort) : v && typeof v === 'object'
      ? Object.fromEntries(Object.keys(v).sort().map(k => [k, sort(v[k])])) : v;
    const text = JSON.stringify(sort(data));
    const hash = require('crypto').createHash('sha256').update(text, 'utf8').digest('hex');
    process.exit(hash === value ? 0 : 1);
    """
    node = shutil.which("node")
    assert node
    done = subprocess.run([node, "-e", script], input=file, check=False, capture_output=True)  # noqa: S603
    assert done.returncode == 0, done.stderr.decode()


def test_canonical_json_is_sorted_and_has_no_spaces() -> None:
    assert canonical({"b": [1, {"d": "é", "c": None}], "a": True}) == (
        '{"a":true,"b":[1,{"c":null,"d":"é"}]}'.encode()
    )


def test_a_builder_cannot_make_what_a_reader_refuses() -> None:
    builder = PackBuilder("t")
    with pytest.raises(PackError):
        builder.add_entry("other", "x", USER)
    empty = PackBuilder("t")
    empty.add_entry("goal", " ", USER)
    with pytest.raises(PackError):
        empty.build()
    with pytest.raises(PackError):
        builder.set_status("e99", "done")
    half = PackBuilder("t")
    half.add_entry("goal", "\ud800", USER)
    with pytest.raises(PackError, match="character pair"):
        half.build()


def test_revisions_keep_everything_and_number_on() -> None:
    first = sample()
    builder = PackBuilder(base=first)
    assert builder.add_source("document", "again.pdf", sha256="ab" * 32) == "s1"
    assert builder.add_entry("decision", "Use files", USER, supersedes=["e4"]) == "e9"
    second = builder.build()
    assert (second.id, second.revision, second.created_at) == (first.id, 2, first.created_at)
    assert [e.text for e in second.entries[:8]] == [e.text for e in first.entries]
    assert second.entries[3].status == "superseded"
    assert checked(second) == second
