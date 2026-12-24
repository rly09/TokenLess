"""Which CI jobs run, and when an earlier result may stand in for them (ADR-029)."""

from __future__ import annotations

import importlib.util
import json
from types import ModuleType

import pytest

from helpers import REPO_ROOT


def _script() -> ModuleType:
    path = REPO_ROOT / "scripts" / "ci_plan.py"
    spec = importlib.util.spec_from_file_location("ci_plan", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PLAN = _script()
CODE = "100644 blob aaa\tpackages/core/src/tokenless_core/cli.py"


def _pairs(jobs: str) -> set[tuple[str, str]]:
    return {(job["os"], job["python"]) for job in json.loads(jobs)}


@pytest.mark.parametrize(
    ("event", "requested", "scope"),
    [
        ("pull_request", "", "quick"),
        ("workflow_dispatch", "quick", "quick"),
        ("workflow_dispatch", "full", "full"),
        ("push", "", "full"),
        ("something_new", "", "full"),
    ],
)
def test_scope(event: str, requested: str, scope: str) -> None:
    assert PLAN.outputs(event, requested, [CODE])["key"].startswith(f"ci-passed-{scope}-")


def test_a_merge_runs_every_supported_combination() -> None:
    plan = PLAN.outputs("push", "", [CODE])
    systems = {"ubuntu-latest", "windows-latest", "macos-latest"}
    pythons = {"3.11", "3.15"}
    assert _pairs(plan["packages"]) == {(s, p) for s in systems for p in pythons}
    assert _pairs(plan["tests"]) == {
        (s, p) for s in systems | {"ubuntu-24.04-arm"} for p in pythons
    }


def test_a_pull_request_still_covers_every_system_and_python() -> None:
    quick = PLAN.outputs("pull_request", "", [CODE])
    full = PLAN.outputs("push", "", [CODE])
    tests = _pairs(quick["tests"])
    assert {system for system, _ in tests} == {system for system, _ in _pairs(full["tests"])}
    assert {python for _, python in tests} == {"3.11", "3.15"}
    assert tests < _pairs(full["tests"])
    assert _pairs(quick["packages"]) < _pairs(full["packages"])


def test_only_untested_text_keeps_the_fingerprint() -> None:
    before = PLAN.fingerprint([CODE])
    for path in ("docs/ROADMAP.md", "docs/deep/NOTE.md", "README.md", "AGENTS.md"):
        assert PLAN.fingerprint([CODE, f"100644 blob bbb\t{path}"]) == before, path
    for path in (
        "docs/PYTHON_API.md",
        "docs/example.py",
        "packages/core/README.md",
        "integrations/skills/tokenless/SKILL.md",
        "research/answers/README.md",
        "tests/golden/equations.md",
        ".github/workflows/ci.yml",
        "requirements-dev.lock",
    ):
        assert PLAN.fingerprint([CODE, f"100644 blob bbb\t{path}"]) != before, path


def test_changed_content_and_mode_change_the_fingerprint() -> None:
    before = PLAN.fingerprint([CODE])
    assert PLAN.fingerprint([CODE.replace("aaa", "bbb")]) != before
    assert PLAN.fingerprint([CODE.replace("100644", "100755")]) != before


def test_a_quick_pass_never_answers_for_a_merge() -> None:
    quick = PLAN.outputs("pull_request", "", [CODE])
    full = PLAN.outputs("push", "", [CODE])
    assert quick["key"] not in {full["key"], full["full-key"]}
    assert quick["full-key"] == full["key"]


def test_a_full_run_by_hand_always_runs() -> None:
    assert PLAN.outputs("workflow_dispatch", "full", [CODE])["reuse"] == "false"
    for event, requested in (("workflow_dispatch", "quick"), ("pull_request", ""), ("push", "")):
        assert PLAN.outputs(event, requested, [CODE])["reuse"] == "true"
