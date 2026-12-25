"""The program that the browser starts: what it answers, and to whom."""

from __future__ import annotations

import ast
import base64
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from context_packs import MODEL, NOW, USER, changed, sample
from helpers import REPO_ROOT
from tokenless_context import Code, PackBuilder, PackStore, Quote, dumps, render_selected
from tokenless_context.browser import EXTENSION_ID, HOST_NAME, ORIGIN, PROTOCOL, registration, wire
from tokenless_context.browser import requests as host
from tokenless_context.browser.host import serve
from tokenless_context.browser.requests import Requests
from tokenless_context.store import FILE_NAME
from tokenless_core import EstimatedCounter, TokenBudget
from tokenless_core.cli import main as tokenless

EXTENSION = REPO_ROOT / "apps" / "extension"


def body(method: str, params: object = None, **changes: object) -> bytes:
    request = {
        "v": PROTOCOL,
        "id": 7,
        "method": method,
        "params": {} if params is None else params,
        **changes,
    }
    return json.dumps(request).encode()


def ask(requests: Requests, method: str, **params: object) -> dict[str, Any]:
    answer = requests.answer(body(method, params))
    assert answer["id"] == 7
    assert "error" not in answer, answer
    result = answer["result"]
    assert isinstance(result, dict)
    return result


def refused(requests: Requests, method: str, **params: object) -> str:
    answer = requests.answer(body(method, params))
    assert answer["id"] == 7
    return str(answer["error"]["code"])


@pytest.fixture
def requests(tmp_path: Path) -> Requests:
    PackStore(tmp_path / FILE_NAME).create(sample(), "work")
    return Requests(tmp_path)


def stored(requests: Requests) -> str:
    return str(ask(requests, "pack.list")["packs"][0]["pack"])


# --- Answers ---


def test_the_stored_packs_are_listed_and_shown(requests: Requests) -> None:
    listed = ask(requests, "pack.list")["packs"]
    assert [(p["title"], p["space"]) for p in listed] == [(sample().title, "work")]
    view = ask(requests, "pack.get", pack=listed[0]["pack"])
    assert [group["title"] for group in view["groups"]] == [
        "Goal", "Requirements", "Decisions", "Next steps", "Code", "Quoted evidence", "Facts",
        "Notes",
    ]  # fmt: skip
    items = {(i["type"], i["id"]): i for group in view["groups"] for i in group["items"]}
    assert items["entry", "e2"]["required"]
    assert items["entry", "e2"]["notes"] == ["contract.pdf, p. 4"]
    assert items["entry", "e4"]["notes"] == ["Written by an AI, not checked"]
    assert items["evidence", "v1"]["notes"] == ["contract.pdf, p. 4", "2 Terms"]
    assert [item["id"] for item in view["superseded"]] == ["e3"]
    assert "abab" not in json.dumps(view)  # the hash of a document is not needed there


def test_the_text_is_that_of_the_package(requests: Requests) -> None:
    pack = stored(requests)
    selection: dict[str, Any] = {
        "pack": pack, "revision": 1, "entries": ["e5", "e6"], "evidence": ["v2"]
    }  # fmt: skip
    pack_object = PackStore(requests._path).load(pack)
    for tokens in (100, 300, 330, 360, 400, 4000):
        expected = render_selected(
            pack_object, EstimatedCounter(), TokenBudget(tokens), ["e5", "e6"], ["v2"]
        )
        found = ask(requests, "pack.render", **selection, budget=tokens, with_text=True)
        assert (found["text"], found["tokens"]) == (expected.text, expected.tokens)
        assert found["status"] == expected.status.value
        again = ask(
            requests, "pack.render", **selection, budget=found["budget_needed"], with_text=False
        )
        assert again["status"] != "budget_insufficient"
        assert again["text"] == ""


def test_the_warnings_are_about_the_text_of_the_preview(tmp_path: Path) -> None:
    tokens = ["ghp_" + letter * 36 for letter in "abc"]
    builder = PackBuilder("Work")
    builder.add_entry("code", "x = 1", USER, code=Code("python", f"src/{tokens[0]}.py"))
    source = builder.add_source("document", "report.pdf")
    builder.add_evidence(source, [Quote("words", 1)], [f"Key {tokens[1]}"])
    builder.add_entry("note", tokens[2], USER)
    built = builder.build(NOW)
    PackStore(tmp_path / FILE_NAME).create(built, "work")
    places = [("entry", "e1"), ("evidence", "v1"), ("entry", "e2")]
    for chosen in ([0, 1, 2], [0], [1], [2], []):
        ids = [places[n] for n in chosen]
        found = ask(
            Requests(tmp_path), "pack.render", pack=built.id, revision=1, budget=4000,
            with_text=True,
            entries=[name for kind, name in ids if kind == "entry"],
            evidence=[name for kind, name in ids if kind == "evidence"],
        )  # fmt: skip
        assert [token in found["text"] for token in tokens] == [n in chosen for n in range(3)]
        assert {(item["type"], item["id"]) for item in found["cautions"]} == set(ids)
        assert not any(token in json.dumps(found["cautions"]) for token in tokens)


def test_an_opened_file_is_shown_and_never_stored(requests: Requests, tmp_path: Path) -> None:
    before = (tmp_path / FILE_NAME).read_bytes()
    builder = PackBuilder("From a file")
    builder.add_entry("note", "zebra", USER)
    pack = builder.build(NOW)
    opened = ask(requests, "pack.open", text=dumps(pack))
    assert opened["outcome"] == "added"
    assert opened["pack"]["pack"] == f"file:{pack.id}"
    assert opened["pack"]["space"] is None
    assert ask(requests, "pack.open", text=dumps(pack))["outcome"] == "unchanged"
    second = PackBuilder(base=pack).build(NOW)
    assert ask(requests, "pack.open", text=dumps(second))["outcome"] == "replaced"
    assert [m["pack"] for m in ask(requests, "pack.find", question="zebra")["matches"]] == [
        f"file:{pack.id}"
    ]
    assert (tmp_path / FILE_NAME).read_bytes() == before
    assert refused(Requests(tmp_path), "pack.get", pack=f"file:{pack.id}") == "PACK_NOT_FOUND"


def test_search_sees_changes_and_sends_only_the_place(requests: Requests, tmp_path: Path) -> None:
    assert ask(requests, "pack.find", question="zebra")["matches"] == []
    index = requests._index
    ask(requests, "pack.find", question="other")
    assert requests._index is index  # nothing changed, so nothing is read again
    builder = PackBuilder("Animals")
    builder.add_entry("fact", "a " * 5000 + "zebra" + " b" * 5000, MODEL)
    PackStore(tmp_path / FILE_NAME).create(builder.build(NOW))
    matches = ask(requests, "pack.find", question="ZEBRA")["matches"]
    assert len(matches) == 1
    assert "zebra" in matches[0]["text"]
    assert len(matches[0]["text"]) < 300
    assert (matches[0]["type"], matches[0]["label"]) == ("entry", "Facts")


def test_a_damaged_pack_does_not_hide_the_others(requests: Requests, tmp_path: Path) -> None:
    store = PackStore(tmp_path / FILE_NAME)
    store.create(sample())
    with store._connect() as connection:
        connection.execute("UPDATE packs SET body = '{}' WHERE space = 'default'")
    found = ask(requests, "pack.find", question="sqlite")
    assert found["matches"]
    assert found["unreadable"] == 1


def test_no_more_than_the_limit(requests: Requests) -> None:
    builder = PackBuilder("Many")
    for n in range(host.MAX_MATCHES + 5):
        builder.add_entry("fact", f"zebra {n}", USER)
    ask(requests, "pack.open", text=dumps(builder.build(NOW)))
    found = ask(requests, "pack.find", question="zebra")
    assert (len(found["matches"]), found["more"]) == (host.MAX_MATCHES, True)


def test_opened_files_are_limited(requests: Requests, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(host, "MAX_OPENED", 1)
    ask(requests, "pack.open", text=dumps(sample()))
    assert refused(requests, "pack.open", text=dumps(sample())) == "PACK_TOO_LARGE"


# --- Wrong requests ---


@pytest.mark.parametrize(
    "data",
    [
        b"", b"{", b"[]", b"null", b"\xff", b"[" * 100_000, b"{}",
        body("hello", id=0), body("hello", id=True), body("hello", id="1"), body("hello", id=2**53),
        body("hello", more=1), body("hello", params=[]), body("hello", {"x": 1}),
        body("unknown"), body("__init__"), body("pack.get"),
        body("pack.get", {"pack": "../../etc/passwd"}), body("pack.get", {"pack": 1}),
        body("pack.get", {"pack": "file:/etc/passwd"}),
        body("pack.open", {"text": 1}), body("pack.open", {"path": "/etc/passwd"}),
        body("pack.find", {"question": "x" * 1001}), body("pack.find", {"question": None}),
    ],
)  # fmt: skip
def test_a_wrong_request_gets_one_answer_without_content(requests: Requests, data: bytes) -> None:
    answer = requests.answer(data)
    assert answer["error"] == {"code": "BAD_REQUEST", "message": "The request has a wrong form."}


@pytest.mark.parametrize(
    "change",
    [
        {"budget": 0}, {"budget": -1}, {"budget": 1.5}, {"budget": True}, {"budget": 10**9},
        {"with_text": 1}, {"revision": "1"}, {"entries": "e1"}, {"entries": [1]},
        {"entries": ["evidence:v1"]}, {"entries": ["e5"] * 5001}, {"evidence": None},
    ],
)  # fmt: skip
def test_a_wrong_selection_is_refused(requests: Requests, change: dict[str, object]) -> None:
    right: dict[str, object] = {
        "pack": stored(requests), "revision": 1, "entries": [], "evidence": [], "budget": 1000,
        "with_text": True,
    }  # fmt: skip
    ask(requests, "pack.render", **right)
    assert refused(requests, "pack.render", **{**right, **change}) == "BAD_REQUEST"


def test_expected_problems_have_their_code(requests: Requests) -> None:
    right: dict[str, object] = {
        "pack": stored(requests), "revision": 1, "entries": [], "evidence": [], "budget": 1000,
        "with_text": True,
    }  # fmt: skip
    assert refused(requests, "pack.render", **{**right, "revision": 2}) == "PACK_CHANGED"
    assert refused(requests, "pack.render", **{**right, "entries": ["e3"]}) == "PACK_INVALID"
    missing = "00000000-0000-4000-8000-000000000000"
    assert refused(requests, "pack.get", pack=missing) == "PACK_NOT_FOUND"
    damaged = changed(sample(), lambda d: d["entries"][0].update(text="secret"), sealed=False)
    answer = requests.answer(body("pack.open", {"text": damaged.decode()}))
    assert answer["error"]["code"] == "PACK_DAMAGED"
    assert "secret" not in json.dumps(answer)
    assert refused(requests, "pack.open", text="\ud800") == "PACK_INVALID"
    assert requests.answer(body("hello", v=2))["error"]["code"] == "PROTOCOL_MISMATCH"


# --- Messages ---


def frames(data: bytes) -> list[dict[str, Any]]:
    stream, found = io.BytesIO(data), []
    while (one := wire.read(stream)) is not None:
        assert len(one) < 1024 * 1024
        found.append(json.loads(one))
    return found


def test_long_answers_are_divided_below_the_limit_of_the_browser() -> None:
    for text in ("😀" * 700_000, '"' * 900_000, "\\\n\0" * 200_000, "a" * 239_900):
        output = io.BytesIO()
        answer = {"id": 3, "result": {"text": text}}
        wire.write(output, answer)
        got = frames(output.getvalue())
        if len(got) > 1:
            assert [part["part"] for part in got] == list(range(got[0]["parts"]))
            assert {part["id"] for part in got} == {3}
            got = [json.loads("".join(part["text"] for part in got))]
        assert got == [answer]


@pytest.mark.parametrize(
    "data", [b"\1", struct.pack("=I", 10) + b"abc", struct.pack("=I", wire.MAX_REQUEST + 1)]
)
def test_a_broken_stream_ends_the_connection(data: bytes) -> None:
    with pytest.raises(wire.BrokenConnection):
        wire.read(io.BytesIO(data))


# --- The program ---


def start(arguments: list[str], data: bytes, folder: Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603 - our own program
        [sys.executable, "-P", "-m", "tokenless_context.browser.host", *arguments],
        input=data,
        capture_output=True,
        check=False,
        env={**os.environ, "TOKENLESS_HOME": str(folder)},
        timeout=60,
    )


def framed(data: bytes) -> bytes:
    return struct.pack("=I", len(data)) + data


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["https://chatgpt.com/"],
        ["chrome-extension://" + "a" * 32 + "/"],
        [ORIGIN.rstrip("/")],
        [ORIGIN + "x"],
        ["x", ORIGIN],
    ],
)
def test_another_origin_gets_no_answer(arguments: list[str], tmp_path: Path) -> None:
    done = start(arguments, framed(body("pack.list")), tmp_path)
    assert (done.returncode, done.stdout) == (1, b"")
    assert not list(tmp_path.iterdir())


def test_the_program_answers_its_extension(tmp_path: Path) -> None:
    PackStore(tmp_path / FILE_NAME).create(sample())
    data = framed(body("hello")) + framed(b"nonsense") + framed(body("pack.list"))
    done = start([ORIGIN], data, tmp_path)
    assert (done.returncode, done.stderr) == (0, b"")
    hello, wrong, listed = frames(done.stdout)
    assert hello["result"]["protocol"] == PROTOCOL
    assert wrong["error"]["code"] == "BAD_REQUEST"
    assert listed["result"]["packs"][0]["title"] == sample().title


def test_an_unexpected_error_logs_no_content(
    requests: Requests, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(_: bytes) -> dict[str, Any]:
        raise RuntimeError("secret")

    monkeypatch.setattr(requests, "answer", fail)
    output = io.BytesIO()
    assert serve(requests, io.BytesIO(framed(b"{}")), output) == 1
    assert output.getvalue() == b""
    assert capsys.readouterr().err == "TokenLess: stopped by RuntimeError.\n"


def test_a_packs_file_of_a_later_version_is_an_error_and_unchanged(tmp_path: Path) -> None:
    store = PackStore(tmp_path / FILE_NAME)
    with store._connect() as connection:
        connection.execute("PRAGMA user_version = 99")
    before = (tmp_path / FILE_NAME).read_bytes()
    assert refused(Requests(tmp_path), "pack.list") == "STORE_UNAVAILABLE"
    assert (tmp_path / FILE_NAME).read_bytes() == before


def test_there_is_no_network_code() -> None:
    network = {"socket", "ssl", "http", "urllib", "requests", "httpx", "aiohttp", "asyncio"}
    for path in (REPO_ROOT / "packages/context/src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert not {alias.name.split(".")[0] for alias in node.names} & network, path
            elif isinstance(node, ast.ImportFrom):
                assert (node.module or "").split(".")[0] not in network, path


# --- Identity and registration ---


def test_the_extension_has_the_id_that_the_program_expects() -> None:
    manifest = json.loads((EXTENSION / "static" / "manifest.json").read_text("utf-8"))
    key = hashlib.sha256(base64.b64decode(manifest["key"], validate=True)).hexdigest()[:32]
    assert "".join(chr(ord("a") + int(digit, 16)) for digit in key) == EXTENSION_ID
    assert sorted(manifest["permissions"]) == [
        "nativeMessaging",
        "scripting",
        "sidePanel",
        "storage",
    ]
    for name in ("host_permissions", "optional_permissions", "content_scripts"):
        assert name not in manifest
    # Asked for one by one, when the user inserts.
    assert manifest["optional_host_permissions"] == [
        "https://chatgpt.com/*",
        "https://claude.ai/*",
        "https://gemini.google.com/*",
        "https://www.perplexity.ai/*",
    ]
    assert manifest["externally_connectable"] == {"ids": []}


def test_the_extension_uses_the_same_name_and_protocol() -> None:
    source = (EXTENSION / "src" / "host.ts").read_text("utf-8")
    assert f'HOST = "{HOST_NAME}"' in source
    assert f"PROTOCOL = {PROTOCOL};" in source


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    if sys.platform == "win32":
        pytest.skip("The registration is for macOS, and its program is a shell script.")
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("TOKENLESS_HOME", str(tmp_path / "my 'packs' $HOME"))
    return tmp_path


def test_install_status_uninstall(home: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = home / "my 'packs' $HOME"
    PackStore(data / FILE_NAME).create(sample())
    assert tokenless(["browser", "status"]) == 1
    assert tokenless(["browser", "install"]) == 0
    assert tokenless(["browser", "install"]) == 0  # again, for example after an update
    folder = home / "Library/Application Support/Google/Chrome/NativeMessagingHosts"
    assert [path.name for path in folder.iterdir()] == [f"{HOST_NAME}.json"]
    manifest = json.loads((folder / f"{HOST_NAME}.json").read_text("utf-8"))
    assert manifest["allowed_origins"] == [ORIGIN]
    assert manifest["type"] == "stdio"
    program = Path(manifest["path"])
    assert program.is_absolute()
    assert program.stat().st_mode & 0o777 == 0o700
    done = subprocess.run(  # noqa: S603 - our own program, without the variables of a terminal
        [program, ORIGIN], input=framed(body("pack.list")), capture_output=True, check=True, env={}
    )
    assert frames(done.stdout)[0]["result"]["packs"][0]["title"] == sample().title
    assert tokenless(["browser", "status"]) == 0
    assert "Connected" in capsys.readouterr().out
    assert tokenless(["browser", "uninstall"]) == 0
    assert not program.exists()
    assert list(folder.iterdir()) == []
    assert (data / FILE_NAME).exists()
    assert tokenless(["browser", "uninstall"]) == 0


def test_a_broken_registration_is_reported_and_repaired(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    made = registration.install(home / "data")
    made.program.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
    assert tokenless(["browser", "status"]) == 1
    made.manifest.write_text("{", encoding="utf-8")
    assert tokenless(["browser", "status"]) == 1
    assert "tokenless browser install" in capsys.readouterr().err
    assert tokenless(["browser", "install"]) == 0
    assert tokenless(["browser", "status"]) == 0


def test_uninstall_keeps_a_program_of_someone_else(home: Path) -> None:
    made = registration.install(home / "data")
    made.program.write_text("#!/bin/sh\n# mine\n", encoding="utf-8")
    assert registration.uninstall()
    assert made.program.exists()


def test_other_systems_are_refused_with_a_reason(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    assert tokenless(["browser", "install", "--data-dir", str(tmp_path / "x")]) == 1
    assert "macOS only" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()
