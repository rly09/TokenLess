"""Context packs through the MCP server."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest
from mcp import Client, StdioServerParameters
from mcp.types import CallToolResult, TextContent

from context_packs import TASKS, sample
from helpers import pdf_with_text
from tokenless_context import (
    FILE_NAME,
    KINDS,
    PackBuilder,
    PackStore,
    parse_reply,
)
from tokenless_core import EstimatedCounter, TokenBudget
from tokenless_core.parsers import PdfiumParser
from tokenless_mcp.cli import main
from tokenless_mcp.server import PackEntryInput, Server
from tokenless_mcp.service import DocumentService
from tokenless_mcp.settings import ServerSettings

TOOLS = {"list_contexts", "load_context", "save_context"}
Scenario = Callable[[Client], Awaitable[None]]


class Rig:
    def __init__(self, tmp_path: Path) -> None:
        self.docs, self.data = tmp_path / "docs", tmp_path / "data"
        self.docs.mkdir()

    def run(self, scenario: Scenario, spaces: tuple[str, ...] = ("work",)) -> None:
        async def session() -> None:
            settings = ServerSettings(
                allowed=(self.docs,),
                data_dir=self.data,
                embedding_model=None,
                pack_spaces=spaces,
            )
            server = Server(DocumentService(settings, parser=PdfiumParser()))
            async with Client(server.mcp, raise_exceptions=True) as client:
                await scenario(client)
            assert server.close(10)

        asyncio.run(session())

    @property
    def store(self) -> PackStore:
        return PackStore(self.data / FILE_NAME)


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


def text(result: CallToolResult) -> str:
    (content,) = result.content
    assert isinstance(content, TextContent)
    return content.text


async def save(client: Client, **arguments: object) -> dict[str, Any]:
    result = await client.call_tool("save_context", arguments)
    assert not result.is_error, text(result)
    assert result.structured_content is not None
    return dict(result.structured_content)


async def failure(client: Client, tool: str, **arguments: object) -> str:
    result = await client.call_tool(tool, arguments)
    assert result.is_error
    return text(result)


def entry(kind: str, words: str, **more: object) -> dict[str, object]:
    return {"kind": kind, "text": words, **more}


def test_without_the_option_there_is_no_access(rig: Rig) -> None:
    async def scenario(client: Client) -> None:
        assert not TOOLS & {tool.name for tool in (await client.list_tools()).tools}
        assert "Context packs" not in (client.instructions or "")

    rig.run(scenario, spaces=())
    assert not (rig.data / FILE_NAME).exists()


def test_the_tools_describe_themselves(rig: Rig) -> None:
    async def scenario(client: Client) -> None:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        assert tools.keys() >= TOOLS
        for name in TOOLS:
            notes = tools[name].annotations
            assert notes is not None
            assert notes.read_only_hint is (name != "save_context")
            assert notes.open_world_hint is False
        assert "Context packs" in (client.instructions or "")

    rig.run(scenario)
    allowed = PackEntryInput.model_json_schema()["properties"]["kind"]["enum"]
    assert set(allowed) == set(KINDS)


def test_one_session_saves_and_the_next_continues(rig: Rig) -> None:
    pdf_with_text(rig.docs / "a.pdf", "The cat sleeps.", "The tax is due in April.")
    saved: dict[str, Any] = {}

    async def first(client: Client) -> None:
        found = await client.call_tool("ingest_document", {"path": "a.pdf"})
        assert found.structured_content is not None
        document = found.structured_content["document_id"]
        reply = await save(
            client,
            title="Taxes",
            entries=[
                entry("goal", "Pay in time"),
                entry("decision", "Use USD", reason="habit"),
                entry("code", "a = 1\n", language="python", path="a.py"),
            ],
            evidence=[{"document_id": document, "question": "When is the tax due?"}],
        )
        assert (reply["revision"], reply["entries"], reply["evidence"]) == (1, 3, 1)
        saved.update(reply)

    async def second(client: Client) -> None:
        listed = (await client.call_tool("list_contexts", {})).structured_content
        assert listed is not None
        (item,) = listed["packs"]
        assert (item["pack_id"], item["title"]) == (saved["pack_id"], "Taxes")
        loaded = text(await client.call_tool("load_context", {"pack_id": item["pack_id"]}))
        assert "[e2] (AI) Use USD" in loaded
        assert "a.pdf, p. 2" in loaded
        assert "The tax is due in April." in loaded
        assert "```python\na = 1\n```" in loaded
        reply = await save(
            client,
            pack_id=item["pack_id"],
            revision=1,
            entries=[entry("decision", "Use EUR", supersedes=["e2"])],
        )
        assert reply["revision"] == 2
        late = await failure(
            client,
            "save_context",
            pack_id=item["pack_id"],
            revision=1,
            entries=[entry("note", "too late")],
        )
        assert "PACK_CHANGED" in late

    rig.run(first)
    rig.run(second)
    pack = rig.store.load(saved["pack_id"])
    assert [e.status for e in pack.entries] == ["active", "superseded", "active", "active"]
    assert {(e.origin.by, e.origin.via) for e in pack.entries} == {("model", "mcp")}
    assert pack.sources[0].title == "a.pdf"


@pytest.mark.parametrize("task", TASKS)
def test_a_task_goes_to_a_second_agent_and_back(rig: Rig, task: str) -> None:
    """Three sessions, as for Claude Code -> Codex -> Claude Code. A script plays the agents."""
    reply, kept = TASKS[task]
    form = parse_reply(reply)
    entries = [
        entry(
            draft.kind,
            draft.text,
            reason=draft.reason,
            language=draft.code.language if draft.code else None,
            path=draft.code.path if draft.code else None,
        )
        for draft in form.drafts
    ]
    packs: list[str] = []

    async def first(client: Client) -> None:
        packs.append((await save(client, title=form.title, entries=entries))["pack_id"])

    async def second(client: Client) -> None:
        loaded = text(await client.call_tool("load_context", {"pack_id": packs[0]}))
        assert [item for item in kept if item not in loaded] == []
        more = [entry("fact", "The second agent was here")]
        await save(client, pack_id=packs[0], revision=1, entries=more)

    async def third(client: Client) -> None:
        loaded = text(await client.call_tool("load_context", {"pack_id": packs[0]}))
        missing = [item for item in (*kept, "The second agent was here") if item not in loaded]
        assert missing == []

    for session in (first, second, third):
        rig.run(session)


def test_other_spaces_cannot_be_reached(rig: Rig) -> None:
    pack = sample()
    rig.data.mkdir()
    rig.store.create(pack, "private")

    async def scenario(client: Client) -> None:
        listed = (await client.call_tool("list_contexts", {})).structured_content
        assert listed == {"packs": [], "more": 0}
        missing = await failure(client, "load_context", pack_id="0" * 36)
        assert await failure(client, "load_context", pack_id=pack.id) == missing
        refused = await failure(
            client, "save_context", pack_id=pack.id, revision=1, entries=[entry("note", "x")]
        )
        assert "PACK_NOT_FOUND" in refused
        await save(client, title="mine", entries=[entry("note", "x")])

    rig.run(scenario, spaces=("work", "home"))
    assert rig.store.load(pack.id) == pack
    assert [item.title for item in rig.store.summaries(["work"])] == ["mine"]


def test_the_whole_reply_is_within_the_budget(rig: Rig) -> None:
    builder = PackBuilder("long")
    user = sample().entries[0].origin
    builder.add_entry("goal", "Ship it", user)
    for number in range(80):
        builder.add_entry("fact", f"Fact {number}: " + "word " * (number % 17), user)
    pack = builder.build()
    rig.data.mkdir()
    rig.store.create(pack, "work")
    counter = EstimatedCounter()

    async def scenario(client: Client) -> None:
        for budget in range(300, 3000, 90):
            arguments = {"pack_id": pack.id, "token_budget": budget, "question": "fact 79"}
            result = await client.call_tool("load_context", arguments)
            limit = TokenBudget(budget, overhead_tokens=0).available(counter.count_type)
            assert counter.count(text(result)) <= limit
            if not result.is_error:
                assert "Ship it" in text(result)

    rig.run(scenario)


def test_a_suggested_budget_is_enough(rig: Rig) -> None:
    builder = PackBuilder("t")
    builder.add_entry("requirement", "word " * 900, sample().entries[0].origin)
    pack = builder.build()
    rig.data.mkdir()
    rig.store.create(pack, "work")

    async def scenario(client: Client) -> None:
        refused = await failure(client, "load_context", pack_id=pack.id, token_budget=400)
        needed = int(refused.split("token_budget=")[1].split(".")[0])
        arguments = {"pack_id": pack.id, "token_budget": needed}
        assert not (await client.call_tool("load_context", arguments)).is_error

    rig.run(scenario)


def test_bad_requests_save_nothing(rig: Rig) -> None:
    pdf_with_text(rig.docs / "a.pdf", "The cat sleeps.")

    async def scenario(client: Client) -> None:
        found = await client.call_tool("ingest_document", {"path": "a.pdf"})
        assert found.structured_content is not None
        document = found.structured_content["document_id"]
        note = [entry("note", "x")]
        for arguments in (
            {"entries": note},
            {"entries": note, "title": "t", "revision": 1},
            {"entries": note, "pack_id": "0" * 36},
            {"entries": [], "title": "t"},
            {"entries": [entry("note", "x", supersedes=["e9"])], "title": "t"},
            {"entries": [entry("code", "x", path="../../x")], "title": "t"},
            {"entries": [entry("opinion", "x")], "title": "t"},
            {
                "entries": note,
                "title": "t",
                "evidence": [{"document_id": document, "question": "xylophone"}],
            },
            {
                "entries": note,
                "title": "t",
                "evidence": [{"document_id": "unknown", "question": "cat"}],
            },
        ):
            await failure(client, "save_context", **arguments)
        reply = await save(client, title="t", entries=[entry("note", "AKIA" + "Q" * 16)])
        assert any("POSSIBLE_SECRET: e1" in warning for warning in reply["warnings"])

    rig.run(scenario)
    assert len(rig.store.summaries()) == 1


def test_the_real_process_with_packs(rig: Rig) -> None:
    arguments = ["-m", "tokenless_mcp", "--allow", str(rig.docs), "--data-dir", str(rig.data)]
    arguments += ["--embedding-model", "none", "--packs", "work"]

    async def session() -> None:
        options = StdioServerParameters(command=sys.executable, args=arguments)
        async with Client(options) as client:
            reply = await save(client, title="t", entries=[entry("goal", "Go")])
            loaded = await client.call_tool("load_context", {"pack_id": reply["pack_id"]})
            assert "[e1] (AI) Go" in text(loaded)

    asyncio.run(session())


@pytest.mark.parametrize("check", [["--check"], []])
def test_unusable_packs_are_a_clear_error_at_the_start(
    rig: Rig, capsys: pytest.CaptureFixture[str], check: list[str]
) -> None:
    base = ["--allow", str(rig.docs), "--data-dir", str(rig.data), "--embedding-model", "none"]
    assert main([*base, "--packs", "../x", *check]) == 1
    assert capsys.readouterr().err.startswith("PACK_INVALID: ")
    (rig.data / FILE_NAME).write_bytes(b"not a database, but long enough to be read" * 100)
    assert main([*base, "--packs", "work", *check]) == 1
    assert capsys.readouterr().err.startswith("STORE_UNAVAILABLE: ")
