"""Imported conversations reach packs, MCP and the browser only when the user saves a message.

`MARKER` stands for private text. All exports here are made up.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from chat_exports import as_file, chatgpt, chatgpt_message, claude, claude_message
from helpers import REPO_ROOT
from tokenless_context import FILE_NAME as PACKS
from tokenless_context import PackStore
from tokenless_context.browser import PROTOCOL
from tokenless_context.browser.requests import Requests
from tokenless_context.conversations import FILE_NAME, ConversationStore
from tokenless_core.cli import main
from tokenless_core.parsers import PdfiumParser
from tokenless_mcp.server import Server
from tokenless_mcp.service import DocumentService
from tokenless_mcp.settings import ServerSettings

MARKER = "quokka"


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A data folder with an empty store of packs and two conversations."""
    folder = tmp_path / "home"
    monkeypatch.setenv("TOKENLESS_HOME", str(folder))
    PackStore(folder / PACKS)
    export = as_file(
        tmp_path / "export.json",
        chatgpt(title=f"{MARKER} title", nodes=[("a1", "root", chatgpt_message(f"A {MARKER}"))]),
        claude(messages=[claude_message("h1", f"Another {MARKER}")]),
    )
    assert main(["chats", "import", str(export)]) == 0
    return folder


def files_with_marker(folder: Path) -> list[str]:
    return sorted(
        path.name
        for path in folder.rglob("*")
        if path.is_file() and MARKER.encode() in path.read_bytes().lower()
    )


def browser_sees(folder: Path) -> str:
    host = Requests(folder)
    calls: tuple[tuple[str, dict[str, str]], ...] = (
        ("hello", {}),
        ("pack.list", {}),
        ("pack.find", {"question": MARKER}),
    )
    answers = [
        host.answer(json.dumps({"v": PROTOCOL, "id": 1, "method": m, "params": p}).encode())
        for m, p in calls
    ]
    assert all("error" not in answer for answer in answers), answers
    found = answers[2]["result"]
    return json.dumps([answers[0], answers[1], {**found, "question": ""}])


def mcp_sees(folder: Path, documents: Path) -> str:
    async def session() -> str:
        settings = ServerSettings(
            allowed=(documents,), data_dir=folder, embedding_model=None, pack_spaces=("default",)
        )
        server = Server(DocumentService(settings, parser=PdfiumParser()))
        async with Client(server.mcp, raise_exceptions=True) as client:
            tools = await client.list_tools()
            packs = await client.call_tool("list_contexts", {})
            assert packs.structured_content is not None
            seen = [tools.model_dump_json(), packs.model_dump_json()]
            for pack in packs.structured_content["packs"]:
                loaded = await client.call_tool("load_context", {"pack_id": pack["pack_id"]})
                seen.append(loaded.model_dump_json())
        assert server.close(10)
        return "\n".join(seen)

    return asyncio.run(session())


def test_nothing_leaves_the_store_until_a_message_is_saved(
    home: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = (home / PACKS).read_bytes()
    reference = ConversationStore(home / FILE_NAME).summaries("chatgpt")[0].id[:8] + ":1"
    # Reading, searching and the preview are not a decision to share anything.
    for command in (["list"], ["show", reference[:8]], ["search", MARKER], ["pack", reference]):
        assert main(["chats", *command]) == 0
    assert MARKER in capsys.readouterr().out
    assert (home / PACKS).read_bytes() == before
    assert files_with_marker(home) == [FILE_NAME]
    assert MARKER not in browser_sees(home)
    assert MARKER not in mcp_sees(home, tmp_path)

    assert main(["chats", "pack", reference, "--title", "Chosen", "--save"]) == 0
    assert files_with_marker(home) == sorted([FILE_NAME, PACKS])
    for seen in (browser_sees(home), mcp_sees(home, tmp_path)):
        assert f"A {MARKER}" in seen
        assert f"Another {MARKER}" not in seen  # the message that was not chosen


def test_the_hosts_do_not_know_the_module() -> None:
    folders = ("context/src/tokenless_context/browser", "mcp/src", "desktop/src")
    for folder in folders:
        sources = list((REPO_ROOT / "packages" / folder).rglob("*.py"))
        assert sources
        for path in sources:
            text = path.read_text(encoding="utf-8")
            assert "tokenless_context.conversations" not in text, path
            assert FILE_NAME not in text, path


def test_messages_of_the_import_do_not_repeat_the_export(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    """Counts, positions and reasons only: no text, title, or name of an attached file."""
    good = claude(
        title=MARKER,
        messages=[
            claude_message("h", MARKER, attachments=[{"file_name": f"{MARKER}.pdf"}]),
            claude_message("x", MARKER, MARKER),
            MARKER,  # type: ignore[list-item]
        ],
    )
    text = json.dumps([good, {"title": MARKER}, {"mapping": {}, "title": MARKER}])
    files = {
        "a.json": text,
        "cut.json": text[:-3],
        "bad.json": f'[{{"mapping": {MARKER}}}, {json.dumps(good)}]',
        "other.json": json.dumps([{"header": MARKER}]),
        "object.json": json.dumps({MARKER: MARKER}),
        "x.zip": f"PK\x03\x04{MARKER}",
    }
    for name, content in files.items():
        (tmp_path / name).write_text(content, encoding="utf-8")
        main(["chats", "import", "--data-dir", str(tmp_path / "home"), str(tmp_path / name)])
    out = capsys.readouterr()
    assert "Not imported: The file, conversation 2: its format is not known." in out.err
    assert "1 damaged messages, 1 messages of an unknown role" in out.out
    assert MARKER not in out.out + out.err + caplog.text
