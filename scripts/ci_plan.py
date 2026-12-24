"""Choose the CI jobs for this event, and name the files that they test (ADR-029).

    python scripts/ci_plan.py EVENT [quick|full]

It prints `name=value` lines for GITHUB_OUTPUT. It needs git and the standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
Jobs = list[dict[str, str]]

PYTHONS = ("3.11", "3.15")
PACKAGE_SYSTEMS = ("ubuntu-latest", "windows-latest", "macos-latest")
TEST_SYSTEMS = (*PACKAGE_SYSTEMS, "ubuntu-24.04-arm")

# Every operating system and both Python versions. macOS minutes cost ten times those of Linux.
QUICK_TESTS = (
    ("ubuntu-latest", "3.11"),
    ("ubuntu-24.04-arm", "3.15"),
    ("windows-latest", "3.15"),
    ("macos-latest", "3.11"),
)
QUICK_PACKAGES = (("ubuntu-latest", "3.15"), ("windows-latest", "3.11"))

# Text that no test and no package reads. A new test that reads such a file must exclude it here.
TESTED_DOCS = {"docs/PYTHON_API.md"}
UNTESTED_ROOT_FILES = {"AGENTS.md", "README.md"}


def scope_of(event: str, requested: str) -> str:
    """A merge always gets every job. Unknown events do too."""
    if event == "pull_request":
        return "quick"
    if event == "workflow_dispatch" and requested == "quick":
        return "quick"
    return "full"


def matrices(scope: str) -> tuple[Jobs, Jobs]:
    """The test jobs and the clean installation jobs."""
    if scope == "quick":
        return _jobs(QUICK_TESTS), _jobs(QUICK_PACKAGES)
    tests = [(system, python) for system in TEST_SYSTEMS for python in PYTHONS]
    packages = [(system, python) for system in PACKAGE_SYSTEMS for python in PYTHONS]
    return _jobs(tests), _jobs(packages)


def _jobs(pairs: tuple[tuple[str, str], ...] | list[tuple[str, str]]) -> Jobs:
    return [{"os": system, "python": python} for system, python in pairs]


def is_untested_text(path: str) -> bool:
    if path in UNTESTED_ROOT_FILES:
        return True
    return path.startswith("docs/") and path.endswith(".md") and path not in TESTED_DOCS


def fingerprint(entries: list[str]) -> str:
    """A hash of `git ls-tree` entries (mode, type, object, tab, path) without untested text."""
    kept = [entry for entry in entries if not is_untested_text(entry.split("\t", 1)[1])]
    return hashlib.sha256("\0".join(sorted(kept)).encode()).hexdigest()


def committed_entries() -> list[str]:
    listed = subprocess.run(
        ["git", "ls-tree", "-r", "-z", "HEAD"],  # noqa: S607 - git of the runner
        capture_output=True,
        check=True,
        cwd=REPO_ROOT,
        encoding="utf-8",
    )
    return [entry for entry in listed.stdout.split("\0") if entry]


def outputs(event: str, requested: str, entries: list[str]) -> dict[str, str]:
    scope = scope_of(event, requested)
    tests, packages = matrices(scope)
    files = fingerprint(entries)
    return {
        "tests": json.dumps(tests),
        "packages": json.dumps(packages),
        "key": f"ci-passed-{scope}-{files}",
        "full-key": f"ci-passed-full-{files}",  # a full pass also answers for a quick one
        # Whoever asks for a full run by hand wants it to run, for example to find a flaky test.
        "reuse": "false" if event == "workflow_dispatch" and scope == "full" else "true",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", help="the name of the GitHub event")
    parser.add_argument("requested", nargs="?", default="", help="the scope of a manual run")
    options = parser.parse_args()
    for name, value in outputs(options.event, options.requested, committed_entries()).items():
        print(f"{name}={value}")


if __name__ == "__main__":
    main()
