"""`tokenless setup`, `doctor` and `optimize`."""

from __future__ import annotations

import hashlib
import json
import socket
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from helpers import REPO_ROOT, pdf_with_text
from tokenless_core import ErrorCode, TokenlessError
from tokenless_core.assets import (
    Asset,
    AssetFile,
    AssetState,
    model_asset,
    tokenizer_asset,
)
from tokenless_core.cli import main
from tokenless_core.export import write_text
from tokenless_core.retrieval.embeddings import MODELS
from tokenless_core.tokenizers.tiktoken_adapter import VOCABULARIES
from tokenless_setup import command
from tokenless_setup.download import download

PHASE0 = REPO_ROOT / "tests" / "fixtures" / "phase0"
CONTENT = b"a small vocabulary" * 100
SEEN: list[dict[str, str]] = []


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        SEEN.append({name.lower(): value for name, value in self.headers.items()})
        if self.path == "/missing":
            self.send_error(404)
            return
        body = CONTENT[:-1] if self.path == "/short" else CONTENT
        body = body + b"more" if self.path == "/long" else body
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[str]:
    SEEN.clear()
    with ThreadingHTTPServer(("127.0.0.1", 0), _Handler) as running:
        thread = threading.Thread(target=running.serve_forever)
        thread.start()
        yield f"http://127.0.0.1:{running.server_address[1]}"
        running.shutdown()
        thread.join()


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


def _file(url: str, folder: Path, content: bytes = CONTENT) -> AssetFile:
    digest = hashlib.sha256(content).hexdigest()
    return AssetFile("words", url, digest, len(content), folder / "new" / "words")


def _asset(file: AssetFile) -> Asset:
    return Asset("words", "counting", "a test server", "MIT", (file,))


# setup


def test_a_verified_download_is_saved(server: str, tmp_path: Path) -> None:
    file = _file(f"{server}/words", tmp_path)
    assert file.state() is AssetState.MISSING
    progress: list[int] = []
    download(file, progress.append)
    assert file.path.read_bytes() == CONTENT
    assert file.state() is AssetState.INSTALLED
    assert progress[-1] == len(CONTENT)
    assert [path.name for path in file.path.parent.iterdir()] == ["words"]


@pytest.mark.parametrize("page", ["short", "long", "missing", "changed"])
def test_a_wrong_download_leaves_nothing_and_keeps_what_was_there(
    server: str, tmp_path: Path, page: str
) -> None:
    content = CONTENT if page != "changed" else CONTENT[::-1]
    file = _file(f"{server}/{page}", tmp_path, content)
    file.path.parent.mkdir()
    file.path.write_bytes(b"older")
    with pytest.raises(TokenlessError) as caught:
        download(file)
    assert caught.value.code is ErrorCode.DOWNLOAD_FAILED
    assert [path.read_bytes() for path in file.path.parent.iterdir()] == [b"older"]


def test_a_server_that_cannot_be_reached_is_a_clear_error(tmp_path: Path) -> None:
    with socket.socket() as taken:  # bound but not listening
        taken.bind(("127.0.0.1", 0))
        file = _file(f"http://127.0.0.1:{taken.getsockname()[1]}/words", tmp_path)
        with pytest.raises(TokenlessError, match=r"could not be downloaded from 127\.0\.0\.1"):
            download(file)


def test_no_stored_password_is_sent(
    server: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    netrc = tmp_path / "netrc"
    netrc.write_text("machine 127.0.0.1 login someone password secret\n", encoding="utf-8")
    monkeypatch.setenv("NETRC", str(netrc))
    download(_file(f"{server}/words", tmp_path))
    assert "authorization" not in SEEN[0]
    assert SEEN[0]["user-agent"] == "model-fetch/1.0"


@pytest.mark.usefixtures("no_network")
@pytest.mark.parametrize("answer", ["", "n", "no", "what", None])
def test_nothing_is_downloaded_without_a_yes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answer: str | None,
) -> None:
    """`None`: no terminal, as in a script or an AI agent."""
    monkeypatch.setattr(sys.stdin, "isatty", lambda: answer is not None, raising=False)
    monkeypatch.setattr("builtins.input", lambda _: answer)
    assert main(["setup", "--embedding-model", "none", "--data-dir", str(tmp_path)]) == 1
    shown = capsys.readouterr().out
    vocabulary = VOCABULARIES["o200k_base"]
    for expected in (vocabulary.url, vocabulary.sha256, "3.6 MB", "License", str(tmp_path)):
        assert expected in shown
    assert "Nothing was downloaded" in shown
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("no_network")
def test_dry_run_shows_everything_and_does_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    model = "all-MiniLM-L6-v2"
    options = ["--embedding-model", model, "--dry-run", "--yes", "--data-dir", str(tmp_path)]
    assert main(["setup", *options]) == 0
    shown = capsys.readouterr().out
    assert all(digest in shown for digest in MODELS[model].files.values())
    assert "Apache-2.0" in shown
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("agreed", [True, False])
def test_after_a_yes_only_missing_files_are_fetched(
    server: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agreed: bool
) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "y")
    asset = _asset(_file(f"{server}/words", tmp_path))
    assert command.run([asset], agreed=agreed, dry_run=False) == 0
    assert asset.state() is AssetState.INSTALLED
    assert command.run([asset], agreed=False, dry_run=False) == 0
    assert len(SEEN) == 1
    asset.files[0].path.write_bytes(b"damaged")
    assert asset.state() is AssetState.DAMAGED
    assert command.run([asset], agreed=True, dry_run=False) == 0
    assert len(SEEN) == 2
    assert asset.state() is AssetState.INSTALLED


def test_every_asset_is_https_pinned_and_has_a_size(tmp_path: Path) -> None:
    assets = [tokenizer_asset(name, tmp_path) for name in VOCABULARIES]
    assets += [model_asset(name, tmp_path) for name in MODELS]
    for file in (file for asset in assets for file in asset.files):
        assert file.url.startswith("https://")
        assert len(file.sha256) == 64
        assert file.size_bytes > 0


def test_missing_downloads_name_the_command_that_installs_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pdf = pdf_with_text(tmp_path / "a.pdf", "The tax is due in May.")
    shared = ["ask", str(pdf), "When is the tax due?", "--data-dir", str(tmp_path / "data")]
    assert main(shared) == 1
    shown = capsys.readouterr().err
    assert "tokenless setup --tokenizer o200k_base" in shown
    assert "--estimate" in shown
    assert f'--data-dir "{tmp_path / "data"}"' in shown
    assert main([*shared, "--estimate", "--method", "hybrid"]) == 1
    shown = capsys.readouterr().err
    assert "--embedding-model bge-small-en-v1.5" in shown
    assert "scripts/" not in shown


# doctor


@pytest.mark.usefixtures("no_network")
def test_doctor_on_a_fresh_computer(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = tmp_path / "not" / "there"
    assert main(["doctor", "--json", "--data-dir", str(data)]) == 0
    result = json.loads(capsys.readouterr().out)
    checks = {check["name"]: check for check in result["checks"]}
    assert result["healthy"] is True
    assert checks["PDF reading"]["level"] == "ok"
    assert checks["Tokenizer"]["level"] == "optional"
    assert checks["Tokenizer"]["fix"].startswith("tokenless setup ")
    assert not (tmp_path / "not").exists()


def test_doctor_reports_problems(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    file = tokenizer_asset("o200k_base", tmp_path / "tokenizers").files[0]
    file.path.parent.mkdir()
    file.path.write_bytes(b"damaged")
    assert main(["doctor", "--data-dir", str(tmp_path)]) == 1
    shown = capsys.readouterr().out
    assert "o200k_base is incomplete or damaged" in shown
    assert "There are problems" in shown
    blocked = tmp_path / "file"
    blocked.write_text("", encoding="utf-8")
    assert main(["doctor", "--data-dir", str(blocked / "data")]) == 1
    assert "cannot be written to" in capsys.readouterr().out


# optimize


@pytest.mark.usefixtures("no_network")
def test_optimize_writes_markdown_and_a_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "mixed.pdf"
    original = (PHASE0 / "mixed_scanned.pdf").read_bytes()
    source.write_bytes(original)
    out, report = tmp_path / "mixed.md", tmp_path / "mixed.json"
    arguments = ["optimize", str(source), "--out", str(out), "--report", str(report), "--estimate"]
    assert main(arguments) == 0
    assert "(scanned images): 2" in capsys.readouterr().err
    markdown = out.read_text(encoding="utf-8")
    assert "<!-- p1 -->" in markdown
    found = json.loads(report.read_text(encoding="utf-8"))
    assert found["source"]["sha256"] == hashlib.sha256(original).hexdigest()
    assert found["source"]["pages_requiring_ocr"] == [2]
    assert found["tokens"]["tokenizer_id"].startswith("estimate/")
    assert found["tokens"]["count_type"] == "estimated"
    assert sum(found["transformation_counts"].values()) == len(found["transformations"])
    assert source.read_bytes() == original
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "mixed.json",
        "mixed.md",
        "mixed.pdf",
    ]

    assert main(["optimize", str(source)]) == 0
    assert capsys.readouterr().out == markdown


def test_optimize_never_overwrites_a_pdf(tmp_path: Path) -> None:
    source = pdf_with_text(tmp_path / "source.pdf", "one")
    other = tmp_path / "other"  # a PDF without the usual ending
    other.write_bytes(source.read_bytes())
    link = tmp_path / "hard-link.md"
    link.hardlink_to(source)
    before = source.read_bytes()
    for target in (source, other, link, tmp_path / "new.pdf", tmp_path / "NEW.PDF"):
        for option in ("--out", "--report"):
            arguments = ["optimize", str(source), option, str(target), "--force", "--estimate"]
            assert main(arguments) == 1
    assert {path.read_bytes() for path in (source, other, link)} == {before}
    assert not (tmp_path / "new.pdf").exists()


def test_optimize_replaces_an_output_only_with_force(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = pdf_with_text(tmp_path / "source.pdf", "one")
    out = tmp_path / "out.md"
    out.write_text("mine", encoding="utf-8")
    assert main(["optimize", str(source), "--out", str(out)]) == 1
    assert "OUTPUT_REFUSED" in capsys.readouterr().err
    assert out.read_text(encoding="utf-8") == "mine"
    assert main(["optimize", str(source), "--out", str(out), "--force"]) == 0
    assert "one" in out.read_text(encoding="utf-8")
    twice = ["--out", str(tmp_path / "x"), "--report", str(tmp_path / "x"), "--estimate"]
    assert main(["optimize", str(source), *twice]) == 1
    assert main(["optimize", str(source), "--out", str(tmp_path / "no" / "x.md")]) == 1


def test_optimize_without_a_tokenizer_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = pdf_with_text(tmp_path / "source.pdf", "one")
    out, report = tmp_path / "out.md", tmp_path / "out.json"
    arguments = ["--out", str(out), "--report", str(report), "--data-dir", str(tmp_path / "data")]
    assert main(["optimize", str(source), *arguments]) == 1
    assert "tokenless setup" in capsys.readouterr().err
    assert not out.exists()
    assert not report.exists()


def test_a_failed_write_keeps_the_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "out.md"
    out.write_text("mine", encoding="utf-8")

    def full(*_: object) -> None:
        raise OSError("no space")

    monkeypatch.setattr(Path, "replace", full)
    with pytest.raises(TokenlessError) as caught:
        write_text(out, "new")
    assert caught.value.code is ErrorCode.OUTPUT_REFUSED
    assert [path.name for path in tmp_path.iterdir()] == ["out.md"]
    assert out.read_text(encoding="utf-8") == "mine"
