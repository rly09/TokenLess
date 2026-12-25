"""`tokenless pack` as a user types it, and a task that moves to another computer and AI tool."""

from __future__ import annotations

import io
import json
import socket
import stat
import sys
from collections.abc import Callable
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import Any

import pytest

from context_packs import TASKS, changed, sample
from helpers import pdf_with_text
from tokenless_context import dumps, loads
from tokenless_core.cli import main

PAGES = ("The cat sleeps all day.", "The tax is due in April.", "A dog barks at night.")
Run = Callable[..., tuple[int, str, str]]


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Run:
    """Every command, through the `tokenless` program, without a network."""

    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)

    def command(
        *arguments: str | Path, home: str = "home", typed: str = ""
    ) -> tuple[int, str, str]:
        monkeypatch.setenv("TOKENLESS_HOME", str(tmp_path / home))
        monkeypatch.setattr(sys, "stdin", io.StringIO(typed))
        code = main(["pack", *map(str, arguments)])
        out = capsys.readouterr()
        return code, out.out, out.err

    return command


def create(run: Run, *more: str | Path) -> str:
    code, out, err = run("create", "--title", "Taxes", "--goal", "Pay in time", *more)
    assert code == 0, err
    return out.split()[1]


def test_create_inspect_export_import_verify(run: Run, tmp_path: Path) -> None:
    pdf = pdf_with_text(tmp_path / "a.pdf", *PAGES)
    before = pdf.read_bytes()
    pack = create(run, "--decision", "Use EUR", "--pdf", pdf, "--question", "When is the tax due?")
    code, out, _ = run("inspect", pack[:8])
    assert code == 0
    assert "- [e1] Pay in time" in out
    assert "[v1] a.pdf, p. 1" in out
    assert "a.pdf, p. 2:\n  > The tax is due in April." in out

    file = tmp_path / "taxes.tokenless.json"
    assert run("export", pack, "--out", file)[0] == 0
    data = file.read_bytes()
    assert str(tmp_path) not in data.decode()  # names of folders stay here
    code, _, err = run("export", pack, "--out", file)
    assert (code, err.split(":")[0]) == (1, "FILE_EXISTS")
    assert file.read_bytes() == data
    if sys.platform != "win32":
        assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert run("export", pack, "--out", tmp_path / "a.md", "--format", "markdown")[0] == 0
    assert "## Goal" in (tmp_path / "a.md").read_text(encoding="utf-8")

    code, out, _ = run("import", file, home="other")
    assert code == 0
    assert f"Imported {pack}" in out
    assert json.loads(run("inspect", pack, "--json", home="other")[1]) == json.loads(data)
    code, out, _ = run("verify", pack, "--pdf", pdf, home="other")
    assert code == 0
    assert "3 of 3 quotes found" in out
    assert pdf.read_bytes() == before


def test_verify_finds_a_quote_that_the_pdf_does_not_have(run: Run, tmp_path: Path) -> None:
    pdf = pdf_with_text(tmp_path / "a.pdf", *PAGES)
    pack = create(run, "--pdf", pdf, "--question", "When is the tax due?")
    file = tmp_path / "a.tokenless.json"
    run("export", pack, "--out", file)

    def forge(data: dict[str, Any]) -> None:
        data["evidence"][0]["quotes"][0]["text"] = "The tax is due in May."

    forged = tmp_path / "forged.json"
    forged.write_bytes(changed(loads(file.read_bytes()), forge))
    assert run("verify", forged)[0] == 0  # the digest was corrected, so only the PDF can tell
    assert "not compared with its source: 1" in run("verify", forged)[1]
    code, out, _ = run("verify", forged, "--pdf", pdf)
    assert code == 1
    assert "NOT FOUND: v1, page 1" in out

    other = pdf_with_text(tmp_path / "b.pdf", "Something else")
    code, _, err = run("verify", file, "--pdf", other)
    assert (code, err.split(":")[0]) == (1, "EVIDENCE_NOT_FOUND")
    file.write_bytes(file.read_bytes().replace(b"April", b"March"))
    code, _, err = run("verify", file)
    assert (code, err.split(":")[0]) == (1, "PACK_DAMAGED")


def test_an_import_never_replaces_silently(run: Run, tmp_path: Path) -> None:
    pack = create(run)
    old, new = tmp_path / "old.json", tmp_path / "new.json"
    run("export", pack, "--out", old)
    assert run("add", pack, "--note", "later")[0] == 0
    run("export", pack, "--out", new)
    code, _, err = run("import", old)
    assert code == 1
    assert "PACK_EXISTS" in err
    assert "--copy" in err
    assert "later" in run("inspect", pack)[1]
    assert "Already stored" in run("import", new)[1]
    code, out, _ = run("import", old, "--copy")
    assert code == 0
    assert pack not in out.splitlines()[0]
    assert len(json.loads(run("list", "--json")[1])) == 2
    assert run("import", old, "--replace")[0] == 0
    assert "later" not in run("inspect", pack)[1]


def test_add_keeps_the_history(run: Run) -> None:
    pack = create(run, "--decision", "Use USD", "--next-step", "Ask the bank")
    code, out, _ = run("add", pack, "--decision", "Use EUR", "--supersedes", "e2", "--done", "e3")
    assert code == 0
    assert "Revision 2" in out
    shown = run("inspect", pack)[1]
    assert "(superseded) Use USD" in shown
    assert "(done) Ask the bank" in shown
    text = run("render", pack)[1]
    assert "Use USD" not in text
    assert "Use EUR" in text
    for wrong in (
        ["add", pack],
        ["add", pack, "--decision", "a", "--fact", "b", "--supersedes", "e1"],
        ["add", pack, "--decision", "a", "--supersedes", "e99"],
        ["add", pack, "--done", "e99"],
    ):
        code, _, err = run(*wrong)
        assert (code, err.split(":")[0]) == (1, "PACK_INVALID")
    assert "Revision 2" in run("verify", pack)[1]


def test_nothing_is_saved_if_the_evidence_is_missing(run: Run, tmp_path: Path) -> None:
    pdf = pdf_with_text(tmp_path / "a.pdf", *PAGES)
    base = ("create", "--title", "t", "--pdf", pdf, "--question")
    assert run(*base, "xylophone zebra")[0] == 3
    assert run(*base, "When is the tax due?", "--evidence-budget", "5")[0] == 4
    assert run("create", "--title", "t", "--question", "x")[0] == 1
    assert run("create", "--goal", "x")[0] == 1
    assert "There are no packs" in run("list")[1]


def test_render_to_a_file_and_too_small_a_budget(run: Run, tmp_path: Path) -> None:
    pack = create(run)
    out = tmp_path / "context.md"
    assert run("render", pack, "--out", out)[0] == 0
    assert "Pay in time" in out.read_text(encoding="utf-8")
    assert run("render", pack, "--out", out)[0] == 1
    code, shown, err = run("render", pack, "--budget", "20")
    assert (code, shown) == (4, "")
    needed = err.split("--budget ")[1].split(".")[0]
    assert run("render", pack, "--budget", needed)[0] == 0


def test_the_terminal_gets_no_control_characters(run: Run, tmp_path: Path) -> None:
    pack = create(run, "--note", "red \x1b[31m text \u202e tfel \x9b2J")
    for command in (["inspect", pack], ["inspect", pack, "--json"]):
        out = run(*command)[1]
        assert not set("\x1b\u202e\x9b") & set(out)
    assert "\x1b[31m" in json.loads(out)["entries"][1]["text"]
    assert "HIDDEN_CHARACTERS: e2" in run("inspect", pack)[2]


def test_secrets_are_named_without_showing_them(run: Run) -> None:
    code, out, err = run("create", "--title", "t", "--note", "key AKIA" + "Q" * 16)
    assert code == 0
    assert "POSSIBLE_SECRET: e1" in err
    assert "QQQQ" not in out + err


def test_delete_and_unknown_packs(run: Run, tmp_path: Path) -> None:
    pack = create(run)
    assert run("delete", pack[:8])[0] == 0
    code, _, err = run("inspect", pack)
    assert (code, err.split(":")[0]) == (1, "PACK_NOT_FOUND")
    assert run("inspect", tmp_path / "missing.json")[0] == 1
    assert b"Pay in time" not in (tmp_path / "home" / "context.sqlite3").read_bytes()


def test_the_program_lists_the_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--help"])
    assert "tokenless pack --help" in capsys.readouterr().out


@pytest.mark.parametrize("task", TASKS)
def test_a_task_moves_from_one_ai_tool_to_another(run: Run, tmp_path: Path, task: str) -> None:
    """Reply of the first AI -> pack -> file -> other computer -> text for the second AI. No model
    takes part here, so this shows what is handed over and not how well a model uses it."""
    reply, kept = TASKS[task]
    assert "# <short title" in run("form")[1]
    code, out, err = run("create", "--form", "-", "--platform", "chatgpt", typed=reply)
    assert code == 0, err
    pack, file = out.split()[1], tmp_path / "task.tokenless.json"
    run("export", pack, "--out", file)
    assert run("import", file, home="other")[0] == 0
    code, text, err = run("render", pack, home="other")
    assert code == 0
    assert [item for item in kept if item not in text] == []
    assert "estimated" in err


def test_unknown_headings_of_a_reply_are_named(run: Run) -> None:
    text = "# T\n## Requirements\n- a\n### For \x1b[31mWindows\n- b\n"
    code, out, err = run("create", "--form", "-", typed=text)
    assert (code, "\x1b" in err) == (0, False)
    assert err.startswith('Warning: the form has no section "For \\u001b[31mWindows".')
    assert "notes" in err
    code, _, err = run("add", out.split()[1], "--form", "-", typed="## Facts\n- c\n")
    assert (code, err) == (0, "")


def test_a_hostile_file_is_refused_or_harmless(run: Run, tmp_path: Path) -> None:
    pack = sample()
    good = dumps(pack).encode()
    for number, data in enumerate((b"", good[:-40], good.replace(b"1.0", b"3.0"), b"\0" * 100)):
        file = tmp_path / f"{number}.json"
        file.write_bytes(data)
        code, out, err = run("import", file)
        assert (code, out) == (1, "")
        assert len(err) < 300
    assert "There are no packs" in run("list")[1]


def test_another_package_cannot_take_a_command_of_the_engine(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = EntryPoint("ask", "nowhere:main", "tokenless.commands")
    monkeypatch.setattr("tokenless_core.cli.entry_points", lambda **_: [fake])
    with pytest.raises(SystemExit):
        main(["ask", "--help"])
    assert "--budget" in capsys.readouterr().out
