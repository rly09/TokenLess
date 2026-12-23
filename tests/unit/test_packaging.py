"""What is shipped: permissive dependencies only, with their notices (ADR-008)."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import tomllib
from types import ModuleType

import pytest

from helpers import REPO_ROOT

CORE = REPO_ROOT / "packages" / "core"
PRODUCTION = {"fonttools", "pypdf", "pypdfium2", "tiktoken"}


def _notices_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "build_notices", REPO_ROOT / "scripts" / "build_notices.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _names(requirements: list[str]) -> set[str]:
    return {re.split(r"[=<>!~ \[;]", item, maxsplit=1)[0].lower() for item in requirements}


def test_dependencies_are_the_reviewed_ones() -> None:
    """A new dependency needs a license review and, usually, a notice."""
    project = tomllib.loads((CORE / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert _names(project["dependencies"]) == PRODUCTION
    assert all("==" in item for item in project["dependencies"])
    for extra in project["optional-dependencies"].values():
        assert "pymupdf" not in _names(extra)
    assert "THIRD_PARTY_NOTICES.txt" in project["license-files"]
    lock = (REPO_ROOT / "requirements-dev.lock").read_text(encoding="utf-8").splitlines()
    assert set(project["dependencies"]) <= set(lock)
    assert "pymupdf" not in _names(lock)
    semantic = project["optional-dependencies"]["semantic"]
    assert _names(semantic) == {"numpy"}
    assert set(semantic) <= set(lock)


def test_bm25_works_without_numpy() -> None:
    code = (
        "import sys; sys.modules['numpy'] = None\n"
        "from tokenless_core import ContextEngine, TokenlessError\n"
        "from tokenless_core.cli import main\n"
        "sys.exit(main(sys.argv[1:]))"
    )
    fixture = REPO_ROOT / "tests" / "fixtures" / "phase0" / "clean_report.pdf"
    with tempfile.TemporaryDirectory() as folder:
        arguments = ["ask", str(fixture), "report", "--estimate", "--data-dir", folder]
        done = subprocess.run(  # noqa: S603 - fixed arguments
            [sys.executable, "-c", code, *arguments], capture_output=True, text=True, check=False
        )
    assert done.returncode == 0, done.stderr
    assert "[p. " in done.stdout


@pytest.mark.parametrize("package", ["pypdfium2", "pypdf", "fonttools"])
def test_notices_contain_every_license_text(package: str) -> None:
    script = _notices_script()
    notices = script.TARGET.read_text(encoding="utf-8")
    texts = script.license_texts(package)
    assert texts
    assert [name for name, text in texts.items() if text not in notices] == []
    if package == "pypdfium2":
        assert any(name.endswith("pdfium.txt") for name in texts)
        assert "The FreeType Project" in notices
        assert "Independent JPEG Group" in notices


def test_default_parser_works_without_pymupdf() -> None:
    """Runs in a new process where importing PyMuPDF fails, even if it is installed."""
    code = (
        "import sys; sys.modules['pymupdf'] = None\n"
        "from pathlib import Path\n"
        "from tokenless_core import ingest\n"
        "from tokenless_core.parsers import PdfiumParser\n"
        "document = ingest(Path(sys.argv[1]), parser=PdfiumParser())\n"
        "print(document.parser, len(document.pages))"
    )
    fixture = REPO_ROOT / "tests" / "fixtures" / "phase0" / "clean_report.pdf"
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [sys.executable, "-c", code, str(fixture)], capture_output=True, text=True, check=True
    )
    assert done.stdout.startswith("pypdfium2-")
