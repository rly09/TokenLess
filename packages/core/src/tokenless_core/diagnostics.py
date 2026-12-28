"""Checks behind `pannier doctor`. They use no network and change nothing."""

from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from tokenless_core.assets import (
    DEFAULT_MODEL,
    DEFAULT_TOKENIZER,
    Asset,
    AssetState,
    model_asset,
    tokenizer_asset,
)
from tokenless_core.errors import TokenlessError
from tokenless_core.pipeline import ingest
from tokenless_core.retrieval.embeddings import MODELS
from tokenless_core.tokenizers.tiktoken_adapter import VOCABULARIES

_REQUIRED = ("fonttools", "pypdf", "pypdfium2", "requests", "tiktoken")
_SAMPLE = "Pannier self test"


class Level(StrEnum):
    OK = "ok"
    OPTIONAL = "optional"  # not installed, and the rest works without it
    PROBLEM = "problem"


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    level: Level
    detail: str
    fix: str = ""


def run_checks(data_dir: Path) -> list[Check]:
    return [
        Check("System", Level.OK, f"{platform.system()} {platform.machine()}"),
        _python(),
        _engine(),
        *(_dependency(name) for name in _REQUIRED),
        _pdf(),
        _data_folder(data_dir),
        *_tokenizers(data_dir),
        _numpy(),
        *_models(data_dir),
        _program("MCP server", "tokenless-mcp", "pannier-mcp"),
        _program("Desktop", "tokenless-desktop", "pannier-desktop"),
    ]


def _python() -> Check:
    level = Level.OK if sys.version_info >= (3, 11) else Level.PROBLEM
    return Check("Python", level, f"{platform.python_version()} at {sys.executable}")


def _installed(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _engine() -> Check:
    found = _installed("tokenless-core")
    if found is None:
        return Check("Engine", Level.PROBLEM, "runs from a folder and is not installed")
    return Check("Engine", Level.OK, f"tokenless-core {found}")


def _dependency(name: str) -> Check:
    found = _installed(name)
    if found is None:
        fix = "pip install --force-reinstall tokenless-core"
        return Check(name, Level.PROBLEM, "not installed", fix)
    return Check(name, Level.OK, found)


def _pdf() -> Check:
    """Reads a small PDF through the same worker process, with the same limits, as any other."""
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "sample.pdf"
            path.write_bytes(_sample_pdf())
            document = ingest(path)
    except TokenlessError as error:
        return Check("PDF reading", Level.PROBLEM, f"{error.code.value}: {error.message}")
    except OSError:
        return Check("PDF reading", Level.PROBLEM, "the temporary folder cannot be used")
    if _SAMPLE not in document.pages[0].raw_text:
        return Check("PDF reading", Level.PROBLEM, "the text of a test page was not found")
    return Check("PDF reading", Level.OK, "a test page was read in a separate process")


def _data_folder(data_dir: Path) -> Check:
    existing = data_dir.absolute()
    while not existing.exists() and existing != existing.parent:
        existing = existing.parent
    if not existing.is_dir() or not os.access(existing, os.W_OK | os.X_OK):
        return Check("Data folder", Level.PROBLEM, f"{data_dir} cannot be written to")
    state = "" if data_dir.exists() else " (created when it is needed)"
    return Check("Data folder", Level.OK, f"{data_dir}{state}")


def _tokenizers(data_dir: Path) -> list[Check]:
    folder = data_dir / "tokenizers"
    return _assets(
        "Tokenizer",
        [tokenizer_asset(name, folder) for name in VOCABULARIES],
        DEFAULT_TOKENIZER,
        lambda name: f"pannier setup --tokenizer {name} --embedding-model none",
        "token counts can only be estimated",
    )


def _models(data_dir: Path) -> list[Check]:
    folder = data_dir / "models"
    return _assets(
        "Search model",
        [model_asset(name, folder) for name in MODELS],
        DEFAULT_MODEL,
        lambda name: f"pannier setup --tokenizer none --embedding-model {name}",
        "search uses keywords only",
    )


def _assets(
    title: str, assets: list[Asset], default: str, fix: Callable[[str], str], without: str
) -> list[Check]:
    """What is there, what is damaged, and the default one if none is installed."""
    states = {asset.name: asset.state() for asset in assets}
    found = []
    for name, state in states.items():
        if state is AssetState.INSTALLED:
            found.append(Check(title, Level.OK, f"{name}, verified"))
        elif state is AssetState.DAMAGED:
            found.append(Check(title, Level.PROBLEM, f"{name} is incomplete or damaged", fix(name)))
    if AssetState.INSTALLED not in states.values() and states[default] is AssetState.MISSING:
        detail = f"{default} is not installed; {without}"
        found.append(Check(title, Level.OPTIONAL, detail, fix(default)))
    return found


def _numpy() -> Check:
    if importlib.util.find_spec("numpy") is None:
        return Check(
            "numpy",
            Level.OPTIONAL,
            "not installed; needed for search by meaning",
            'pip install "tokenless-core[semantic]"',
        )
    return Check("numpy", Level.OK, _installed("numpy") or "installed")


def _program(title: str, package: str, command: str) -> Check:
    found = _installed(package)
    if found is None:
        return Check(title, Level.OPTIONAL, "not installed", f"pip install {package}")
    path = shutil.which(command, path=str(Path(sys.executable).parent)) or shutil.which(command)
    return Check(title, Level.OK, f"{found} at {path}" if path else found)


def _sample_pdf() -> bytes:
    content = f"BT /F1 12 Tf 72 720 Td ({_SAMPLE}) Tj ET".encode()
    objects = (
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length %d>>stream\n%s\nendstream" % (len(content), content),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    )
    data = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj%s endobj\n" % (number, body)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    size = len(objects) + 1
    return (
        data
        + b"xref\n0 %d\n0000000000 65535 f \n%strailer<</Size %d/Root 1 0 R>>\n"
        % (
            size,
            table,
            size,
        )
        + b"startxref\n%d\n%%%%EOF\n" % len(data)
    )
