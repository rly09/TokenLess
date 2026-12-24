"""The reviewed references: version 1 plus a list of recorded changes, and nothing else."""

from __future__ import annotations

import copy
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from answers.data import HERE, read_lines

VERSIONS = HERE / "versions"
ORIGINAL = VERSIONS / "references-v1.jsonl"  # never edited; its hash is part of the freeze
CHANGES = VERSIONS / "changes-v2.json"


def load_changes(path: Path = CHANGES) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["changes"]
    return changes


def apply_changes(
    references: Sequence[dict[str, Any]], changes: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Raises if a recorded old value is not what the reference holds."""
    result = {item["id"]: copy.deepcopy(item) for item in references}
    for change in changes:
        item, field = result[change["id"]], change["field"]
        if item[field] != change["before"]:
            raise ValueError(f"{change['id']}: {field} differs from the recorded old value.")
        item[field] = change["after"]
    return list(result.values())


def reviewed_references() -> list[dict[str, Any]]:
    return apply_changes(list(read_lines(ORIGINAL)), load_changes())
