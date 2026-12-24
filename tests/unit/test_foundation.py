"""Configuration, errors, logging, intake and architecture boundaries."""

from __future__ import annotations

import ast
import logging
from pathlib import Path

import pytest

from helpers import LOCKED_PDF, REPO_ROOT, installed_parsers, pdf_with_text
from tokenless_core import EngineConfig, ErrorCode, Limits, TokenlessError, ingest, load_config
from tokenless_core.log import log_event

CORE = REPO_ROOT / "packages" / "core" / "src" / "tokenless_core"


def test_config_loads_overrides_and_changes_fingerprint(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("[limits]\nmax_pages = 5\n[furniture]\nenabled = false\n", encoding="utf-8")
    config = load_config(path)
    assert config.limits.max_pages == 5
    assert not config.furniture.enabled
    assert config.fingerprint() != EngineConfig().fingerprint()
    assert EngineConfig().fingerprint() == EngineConfig().fingerprint()


@pytest.mark.parametrize(
    "content",
    [
        "[limits]\nmax_page = 5",
        "[limit]\nmax_pages = 5",
        '[limits]\nmax_pages = "5"',
        "[limits]\nmax_pages = true",
        "[limits]\nmax_pages = 0",
        "[furniture]\nmin_page_fraction = 0.1",
        "limits = 3",
        "not toml",
    ],
)
def test_config_rejects_mistakes(tmp_path: Path, content: str) -> None:
    path = tmp_path / "config.toml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(TokenlessError) as caught:
        load_config(path)
    assert caught.value.code is ErrorCode.INVALID_CONFIG


def expect_error(path: Path, code: ErrorCode, limits: Limits | None = None) -> TokenlessError:
    """Every installed parser must report the same structured error."""
    for parser in installed_parsers():
        with pytest.raises(TokenlessError) as caught:
            ingest(path, limits, parser)
        assert caught.value.code is code, parser.parser_id
        assert str(path) not in caught.value.message
    return caught.value


def test_missing_and_non_pdf_files(tmp_path: Path) -> None:
    expect_error(tmp_path / "missing.pdf", ErrorCode.FILE_NOT_FOUND)
    expect_error(tmp_path, ErrorCode.FILE_NOT_FOUND)
    fake = tmp_path / "fake.pdf"
    fake.write_text("hello", encoding="utf-8")
    expect_error(fake, ErrorCode.UNSUPPORTED_FILE_TYPE)


def test_corrupt_pdf(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.pdf"
    path.write_bytes(b"%PDF-1.7\n" + b"garbage " * 50)
    expect_error(path, ErrorCode.PDF_CORRUPT)


def test_truncated_pdf_never_raises_an_unstructured_error(tmp_path: Path) -> None:
    whole = pdf_with_text(tmp_path / "whole.pdf", "one", "two").read_bytes()
    path = tmp_path / "cut.pdf"
    for size in range(10, len(whole), 97):
        path.write_bytes(whole[:size])
        for parser in installed_parsers():
            try:
                ingest(path, parser=parser)
            except TokenlessError as error:
                assert error.code is ErrorCode.PDF_CORRUPT  # noqa: PT017 - success is allowed


def test_encrypted_pdf() -> None:
    assert expect_error(LOCKED_PDF, ErrorCode.PDF_ENCRYPTED).to_dict()["stage"] == "extraction"


def test_limits(tmp_path: Path) -> None:
    path = pdf_with_text(tmp_path / "two.pdf", "one", "two")
    expect_error(path, ErrorCode.PAGE_LIMIT_EXCEEDED, Limits(max_pages=1))
    expect_error(path, ErrorCode.FILE_TOO_LARGE, Limits(max_file_bytes=100))
    expect_error(path, ErrorCode.TIME_LIMIT_EXCEEDED, Limits(max_seconds=1e-9))


def test_logs_carry_no_content_or_names(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = pdf_with_text(tmp_path / "patient-smith.pdf", "secret diagnosis")
    with caplog.at_level(logging.DEBUG, logger="tokenless"):
        ingest(path)
    assert "document_ingested" in caplog.text
    assert "secret" not in caplog.text
    assert "smith" not in caplog.text


def test_log_event_rejects_free_text() -> None:
    with pytest.raises(ValueError, match="allow-listed"):
        log_event("x", text="content")
    with pytest.raises(ValueError, match="identifier"):
        log_event("x", stage="some extracted sentence")


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    return found


def test_module_boundaries() -> None:
    """ADR-008: PDF libraries stay behind one adapter, PyMuPDF out. Core has no network code."""
    network = {"socket", "ssl", "http", "urllib", "requests", "httpx", "aiohttp"}
    for path in CORE.rglob("*.py"):
        imports = _imports(path)
        assert not imports & network, path
        assert not imports & {"pymupdf", "fitz", "pymupdf_reference"}, path
        if path.name != "pdfium_parser.py":
            assert not imports & {"pypdfium2", "pypdfium2_raw"}, path
        if path.name != "_glyph_names.py":
            assert not imports & {"pypdf", "fontTools"}, path
        if path.name != "tiktoken_adapter.py":
            assert "tiktoken" not in imports, path
        if path.name != "bert.py":
            assert "numpy" not in imports, path  # optional: BM25 works without it
