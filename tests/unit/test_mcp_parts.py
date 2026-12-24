"""The parts of the MCP server that need no protocol: access, jobs, replies and packaging."""

from __future__ import annotations

import ast
import asyncio
import os
import re
import subprocess
import sys
import threading
import tomllib
from pathlib import Path

import pytest

from helpers import REPO_ROOT
from tokenless_core import ErrorCode, TokenlessError
from tokenless_core.chunking import Chunk, Span
from tokenless_core.models import BlockType
from tokenless_mcp.access import AllowedFolders
from tokenless_mcp.cli import main
from tokenless_mcp.errors import ServerError, ServerErrorCode
from tokenless_mcp.jobs import JobPool, Progress
from tokenless_mcp.partial import _units
from tokenless_mcp.render import extract, page_ranges
from tokenless_mcp.settings import ServerSettings

ADAPTER = REPO_ROOT / "packages" / "mcp"


# Access


@pytest.fixture
def folders(tmp_path: Path) -> Path:
    for name in ("open/sub", "secret", "open-not"):
        (tmp_path / name).mkdir(parents=True)
    for name in ("open/a.pdf", "open/sub/b.pdf", "secret/c.pdf", "open-not/d.pdf"):
        (tmp_path / name).write_bytes(b"%PDF-")
    return tmp_path


def refused(access: AllowedFolders, path: str) -> bool:
    try:
        access.resolve(path)
    except ServerError as error:
        shown = bool(path.strip()) and path in error.message
        return error.code is ServerErrorCode.PATH_NOT_ALLOWED and not shown
    return False


def test_files_in_allowed_folders(folders: Path) -> None:
    access = AllowedFolders([folders / "open"])
    expected = (folders / "open" / "sub" / "b.pdf").resolve()
    assert access.resolve(str(folders / "open" / "sub" / "b.pdf")) == expected
    assert access.resolve("sub/b.pdf") == expected
    assert access.resolve("sub/../sub/b.pdf") == expected
    # Missing, but allowed: the engine reports it, so the model learns that the name is wrong.
    assert access.resolve("missing.pdf").name == "missing.pdf"


def test_a_relative_path_is_searched_in_every_folder(folders: Path) -> None:
    access = AllowedFolders([folders / "open", folders / "secret"])
    assert access.resolve("c.pdf") == (folders / "secret" / "c.pdf").resolve()


def test_paths_elsewhere_are_refused(folders: Path) -> None:
    access = AllowedFolders([folders / "open"])
    outside = [
        str(folders / "secret" / "c.pdf"),
        str(folders / "open-not" / "d.pdf"),  # the same beginning is not the same folder
        "../secret/c.pdf",
        str(folders / "open" / ".." / "secret" / "c.pdf"),
        "~/c.pdf",
        "~no-such-user-here/c.pdf",
        "/etc/passwd",
        "//server/share/c.pdf",
        "",
        "a\0.pdf",
    ]
    assert [path for path in outside if not refused(access, path)] == []


def test_an_outside_path_is_refused_without_looking_at_the_disk(
    folders: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    access = AllowedFolders([folders / "open"])

    def fail(*_: object, **__: object) -> None:
        raise AssertionError("the disk was read")

    monkeypatch.setattr(Path, "resolve", fail)
    monkeypatch.setattr(Path, "is_file", fail)
    assert refused(access, str(folders / "secret" / "c.pdf"))


@pytest.mark.skipif(os.name == "nt", reason="links need special rights on Windows")
def test_links(folders: Path) -> None:
    (folders / "open" / "out.pdf").symlink_to(folders / "secret" / "c.pdf")
    (folders / "open" / "outside").symlink_to(folders / "secret")
    (folders / "open" / "in.pdf").symlink_to(folders / "open" / "a.pdf")
    (folders / "open" / "loop.pdf").symlink_to(folders / "open" / "loop.pdf")
    (folders / "alias").symlink_to(folders / "open")
    access = AllowedFolders([folders / "open"])
    assert refused(access, "out.pdf")
    assert refused(access, "outside/c.pdf")
    assert access.resolve("in.pdf") == (folders / "open" / "a.pdf").resolve()
    access_by_alias = AllowedFolders([folders / "alias"])
    assert access_by_alias.resolve(str(folders / "alias" / "a.pdf")).name == "a.pdf"
    assert access_by_alias.resolve(str((folders / "open").resolve() / "a.pdf")).name == "a.pdf"


def test_nothing_is_allowed_by_default(folders: Path) -> None:
    for wrong in ([], [folders / "missing"], [folders / "open" / "a.pdf"]):
        with pytest.raises(TokenlessError) as caught:
            AllowedFolders(wrong)
        assert caught.value.code is ErrorCode.INVALID_CONFIG


# Jobs


def test_a_repeated_call_joins_the_work_that_a_cancelled_call_started() -> None:
    release, calls = threading.Event(), []

    def work(_: Progress) -> str:
        calls.append(1)
        assert release.wait(10)
        return "done"

    async def scenario() -> str:
        pool = JobPool("test", 1, 5)
        first = asyncio.create_task(pool.run("same", work))
        await asyncio.sleep(0.05)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        second = asyncio.create_task(pool.run("same", work))
        await asyncio.sleep(0.05)
        release.set()
        result = await second
        assert pool.close(5)
        return result

    assert asyncio.run(scenario()) == "done"
    assert len(calls) == 1


def test_work_is_bounded_and_the_rest_is_refused() -> None:
    lock, release = threading.Lock(), threading.Event()
    both = threading.Barrier(2)
    running = highest = 0

    def work(_: Progress) -> None:
        nonlocal running, highest
        with lock:
            running += 1
            highest = max(highest, running)
        if not release.is_set():
            both.wait(10)
            assert release.wait(10)
        with lock:
            running -= 1

    async def scenario() -> list[object]:
        pool = JobPool("test", 2, 3)
        tasks = [asyncio.create_task(pool.run(n, work)) for n in range(9)]
        await asyncio.sleep(0.05)
        release.set()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        await pool.run("again", work)  # the places are free again
        assert pool.close(5)
        return list(results)

    results = asyncio.run(scenario())
    assert highest == 2
    errors = [item for item in results if isinstance(item, ServerError)]
    assert [error.code for error in errors] == [ServerErrorCode.SERVER_BUSY] * 4
    assert results.count(None) == 5


def test_progress_grows_and_closing_ends_the_work() -> None:
    reports: list[tuple[float, str]] = []

    def work(progress: Progress) -> None:
        for number in range(1000):
            progress.step(f"step {number}")
            threading.Event().wait(0.02)

    async def report(seconds: float, message: str) -> None:
        reports.append((seconds, message))

    async def scenario() -> None:
        pool = JobPool("test", 1, 1)
        task = asyncio.create_task(pool.run("a", work, report))
        while len(reports) < 2:
            await asyncio.sleep(0.05)
        assert pool.close(5)
        with pytest.raises(ServerError) as caught:
            await task
        assert caught.value.code is ServerErrorCode.SERVER_STOPPING
        with pytest.raises(ServerError):
            await pool.run("b", work)

    asyncio.run(scenario())
    assert reports[0][0] < reports[1][0]
    assert reports[0][1].startswith("step")


# Replies


def test_page_ranges() -> None:
    assert page_ranges([3, 1, 2, 7, 7]) == "1-3, 7"
    assert page_ranges([]) == ""
    assert page_ranges(range(1, 2001)) == "1-2000"
    assert page_ranges(range(1, 101, 2)).endswith("23 and 38 more")


def test_an_extract_shows_the_match_and_its_cuts() -> None:
    text = "First words. " * 40 + "The deposit is refundable. " + "Other words. " * 60
    found = extract(text, {"deposit": 1.0})
    assert found.startswith("[...] The deposit is refundable.")
    assert found.endswith("[...]")
    assert len(found) < 420
    assert extract("Short text.", {"none": 1.0}) == "Short text."
    assert len(extract("x" * 5000, {})) < 420


def test_an_extract_prefers_rare_words_over_many_common_ones() -> None:
    """As in the paper of the Phase B test: the answer was just behind the cut."""
    common = "The models use molecules and atoms of the dataset. "
    text = common + "Grids cover the points. " * 14 + "We ignore P, I and B as they are rare. "
    text += "Other words. " * 60
    weights = {"model": 0.2, "molecul": 0.2, "atom": 0.2, "dataset": 0.2, "ignor": 3.0}
    assert "We ignore P, I and B" in extract(text, weights)


def test_an_extract_at_the_end_shows_what_comes_before() -> None:
    text = "Other words. " * 60 + "The deposit is refundable."
    found = extract(text, {"deposit": 1.0})
    assert found.endswith("Other words. The deposit is refundable.")
    assert 300 < len(found) <= 420


# Parts of a passage


def test_a_score_does_not_depend_on_the_hash_seed() -> None:
    code = (
        "from tokenless_mcp.partial import score;"
        "words = [f'word{n}' for n in range(40)];"
        "print(repr(score(' '.join(words), {w: 1 / (n + 3) for n, w in enumerate(words)})))"
    )
    results = {
        subprocess.run(  # noqa: S603 - fixed arguments
            [sys.executable, "-c", code],
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        ).stdout
        for seed in ("1", "2", "3", "4")
    }
    assert len(results) == 1
    assert float(results.pop()) > 0


def test_only_paragraphs_are_divided_and_a_repeated_header_stays() -> None:
    table = Span("p2-n1", 2, BlockType.TABLE, 0, 9, "A. B. C.\n")
    header = Span("p3-n1", 3, BlockType.TABLE, 0, 4, "Head", repeated=True)
    rows = Span("p3-n1", 3, BlockType.TABLE, 9, 13, "Rows")
    prose = Span("p1-n1", 1, BlockType.PARAGRAPH, 0, 26, "One is here. Two is there.")
    units = _units(Chunk(0, (), (prose, table, header, rows)))
    assert [[span.text for span in unit] for unit in units] == [
        ["One is here. "],
        ["Two is there."],
        ["A. B. C.\n"],
        ["Head", "Rows"],
    ]
    assert [(unit[0].start, unit[0].end) for unit in units[:2]] == [(0, 13), (13, 26)]


# Settings, command line, packaging


@pytest.mark.parametrize(
    "wrong",
    [
        {"default_budget": 100},
        {"default_budget": 5000, "max_budget": 4000},
        {"embed_limit": -1},
        {"max_parsers": 0},
        {"embedding_model": "unknown"},
    ],
)
def test_settings_reject_mistakes(tmp_path: Path, wrong: dict[str, object]) -> None:
    with pytest.raises(TokenlessError) as caught:
        ServerSettings(allowed=(tmp_path,), data_dir=tmp_path, **wrong)  # type: ignore[arg-type]
    assert caught.value.code is ErrorCode.INVALID_CONFIG


def test_check_shows_the_settings(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = ["--data-dir", str(tmp_path / "data")]
    assert main(["--check", "--allow", str(tmp_path), *data]) == 0
    output = capsys.readouterr().out
    assert str(tmp_path.resolve()) in output
    assert "estimated" in output
    assert "tokenless setup " in output
    assert f'--data-dir "{tmp_path / "data"}"' in output  # where this server looks
    assert main(["--check", *data]) == 1
    assert "--allow" in capsys.readouterr().err
    # No vocabulary: an error, never a silent substitute (ADR-011).
    assert main(["--check", "--allow", str(tmp_path), "--model", "gpt-5", *data]) == 1
    assert "TOKENIZER_UNAVAILABLE" in capsys.readouterr().err


def test_parser_processes_do_not_load_the_protocol() -> None:
    """They import the main module again. Loading the SDK there would cost time and memory."""
    code = (
        "import sys, tokenless_mcp.__main__\n"
        "sys.exit(any(name in sys.modules for name in ('mcp', 'pydantic', 'tokenless_mcp.server')))"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0  # noqa: S603 - fixed arguments


def test_the_skill_names_what_exists() -> None:
    skill = REPO_ROOT / "integrations" / "skills" / "tokenless" / "SKILL.md"
    text = skill.read_text(encoding="utf-8")
    assert text.startswith("---\nname: tokenless\ndescription: ")
    sources = "".join(
        path.read_text(encoding="utf-8")
        for path in (ADAPTER / "src" / "tokenless_mcp").glob("*.py")
    )
    names = set(re.findall(r"`([a-zA-Z]+_[a-zA-Z_]+)`", text))
    assert {"ingest_document", "retrieve_context", "weak_match"} <= names
    assert {
        name for name in names if name not in sources and name != "budget_insufficient"
    } == set()


def test_the_core_does_not_know_the_adapter() -> None:
    for path in (REPO_ROOT / "packages" / "core" / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            assert not {name.split(".")[0] for name in names} & {"mcp", "tokenless_mcp"}, path


def test_dependencies_are_the_reviewed_ones() -> None:
    project = tomllib.loads((ADAPTER / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    core = tomllib.loads(
        (REPO_ROOT / "packages" / "core" / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]
    lock = (REPO_ROOT / "requirements-dev.lock").read_text(encoding="utf-8").splitlines()
    sdk, context, engine = project["dependencies"]
    name, lowest = sdk.removesuffix(",<3").split(">=")
    assert name == "mcp"
    assert f"mcp=={lowest}" in lock  # the tested version is the lowest one allowed
    assert engine == f"tokenless-core>={core['version']},<0.2"
    assert context == f"tokenless-context>={core['version']},<0.2"
