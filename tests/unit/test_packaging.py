"""What is shipped: permissive dependencies only, with their notices (ADR-008)."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import tomllib
from importlib.metadata import PackageNotFoundError, distribution
from types import ModuleType
from typing import Any

import pytest
from packaging.requirements import Requirement

from helpers import REPO_ROOT

CORE = REPO_ROOT / "packages" / "core"
PRODUCTION = {"fonttools", "pypdf", "pypdfium2", "requests", "tiktoken"}
PACKAGES = ("core", "context", "mcp", "desktop")
OWN = {"tokenless-core", "tokenless-context"}
LOCK = (REPO_ROOT / "requirements-dev.lock").read_text(encoding="utf-8").splitlines()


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
    for extra in project["optional-dependencies"].values():
        assert "pymupdf" not in _names(extra)
    assert "THIRD_PARTY_NOTICES.txt" in project["license-files"]
    assert "pymupdf" not in _names(LOCK)
    semantic = project["optional-dependencies"]["semantic"]
    assert _names(semantic) == {"numpy"}


def _project(package: str) -> dict[str, Any]:
    path = REPO_ROOT / "packages" / package / "pyproject.toml"
    project: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))["project"]
    return project


@pytest.mark.parametrize("package", PACKAGES)
def test_dependency_ranges_start_at_the_tested_version(package: str) -> None:
    """`name>=X,<Y`, where the lock has `name==X`. So a range never allows an older version than
    the tested one, always has an upper limit, and cannot be changed without the lock."""
    project = _project(package)
    extras = project.get("optional-dependencies", {})
    found = [*project["dependencies"], *extras.get("semantic", [])]
    own = f">={_project('core')['version']},<0.2"
    for item in found:
        match = re.fullmatch(r"([\w-]+)(?:\[\w+\])?>=([\d.]+),<([\d.]+)(; .+)?", item)
        assert match, item
        name, lowest, limit, marker = match.groups()
        if name in OWN:
            assert item.endswith(own)
            continue
        assert f"{name}=={lowest}{marker or ''}" in LOCK, item
        lowest_parts, limit_parts = ([int(n) for n in v.split(".")] for v in (lowest, limit))
        assert limit_parts > lowest_parts, item


def test_packages_have_the_same_version_and_block_an_accidental_upload() -> None:
    projects = [_project(package) for package in PACKAGES]
    assert len({project["version"] for project in projects}) == 1
    for project in projects:
        assert "Private :: Do Not Upload" in project["classifiers"]
        assert "THIRD_PARTY_NOTICES.txt" in project["license-files"]


def _installs(package: str) -> set[str]:
    """Everything that pip installs with a package on this system, without the extras."""
    found: set[str] = set()
    waiting = [Requirement(item) for item in _project(package)["dependencies"]]
    while waiting:
        item = waiting.pop()
        name = re.sub(r"[-_.]+", "-", item.name).lower()
        if name in found or name in OWN:
            continue
        try:
            requires = distribution(name).requires or []
        except PackageNotFoundError:
            pytest.fail(f"{name} is needed by tokenless-{package} and is not in the lock")
        found.add(name)
        for requirement in map(Requirement, requires):
            marker = requirement.marker
            if marker is None or any(marker.evaluate({"extra": e}) for e in ("", *item.extras)):
                waiting.append(requirement)
    return found


@pytest.mark.parametrize("package", PACKAGES)
def test_every_installed_package_is_named_in_the_notices(package: str) -> None:
    script = _notices_script()
    listed = script.NOTICES[package].keys()
    core = script.NOTICES["core"].keys()
    assert _installs(package) <= listed | core | script.NOT_INCLUDED.keys()
    notices = script.target(package).read_text(encoding="utf-8")
    assert all(f"{name}: " in notices for name in script.NOT_INCLUDED)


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


def _notice_pairs() -> list[tuple[str, str]]:
    notices: dict[str, dict[str, str]] = _notices_script().NOTICES
    return [(package, name) for package, listed in notices.items() for name in listed]


@pytest.mark.parametrize(("owner", "package"), _notice_pairs())
def test_notices_contain_every_license_text(owner: str, package: str) -> None:
    script = _notices_script()
    notices = script.target(owner).read_text(encoding="utf-8")
    texts = script.license_texts(package)
    assert texts
    assert [name for name, text in texts.items() if text not in notices] == []
    if package == "pypdfium2":
        assert any(name.endswith("pdfium.txt") for name in texts)
        assert "The FreeType Project" in notices
        assert "Independent JPEG Group" in notices


def test_the_bundled_typeface_comes_with_its_license() -> None:
    script = _notices_script()
    text = (REPO_ROOT / "brand" / "fonts" / "OFL.txt").read_text(encoding="utf-8").strip()
    assert "SIL OPEN FONT LICENSE" in text.upper()
    assert text in script.target("desktop").read_text(encoding="utf-8")
    fonts = REPO_ROOT / "packages" / "desktop" / "src" / "tokenless_desktop" / "ui" / "fonts"
    assert {path.name for path in fonts.iterdir()} == {"anek-latin.woff2", "OFL.txt"}


@pytest.mark.parametrize(
    ("package", "ending"), [("core", ""), ("mcp", "-mcp"), ("desktop", "-desktop")]
)
def test_the_commands_keep_their_former_names(package: str, ending: str) -> None:
    """Configurations of AI tools and scripts that were written for TokenLess still work."""
    scripts = _project(package)["scripts"]
    assert set(scripts) == {f"pannier{ending}", f"tokenless{ending}"}
    assert len(set(scripts.values())) == 1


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
