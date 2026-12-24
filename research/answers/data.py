"""Reference answers, and the freeze that ties every input of an evaluation to a hash."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / ".cache"
WORK = CACHE / "answers"  # document text and raw model output stay here
QUESTIONS = HERE.parent / "retrieval" / "questions.jsonl"
CORRECTIONS = HERE.parent / "retrieval" / "evidence_corrections.json"
REFERENCES = HERE / "references.jsonl"
EXPERIMENT = HERE / "experiment.json"
FREEZE = HERE / "freeze.json"
STATUS = HERE / "review" / "review_status.json"
SPLITS = ("development", "test")
HUMAN, NOBODY = "human-reviewed", "not-reviewed"


@dataclass(frozen=True)
class Reference:
    """Drafted from the source PDF. It is never derived from a retrieval result."""

    id: str
    answerable: bool
    answer: str
    required: tuple[str, ...]  # without one of these the answer is not correct
    qualifiers: tuple[str, ...]  # conditions and details that make the answer complete
    numbers: tuple[tuple[str, ...], ...]  # every group is needed; one spelling of it is enough
    pages: tuple[int, ...]
    evidence: tuple[tuple[int, str], ...]
    review_note: str


def load_references(path: Path = REFERENCES) -> dict[str, Reference]:
    result = {}
    for item in read_lines(path):
        result[item["id"]] = Reference(
            id=item["id"],
            answerable=item["answerable"],
            answer=item["answer"],
            required=tuple(item["required"]),
            qualifiers=tuple(item["qualifiers"]),
            numbers=tuple(tuple(group) for group in item["numbers"]),
            pages=tuple(item["pages"]),
            evidence=tuple((e["page"], e["quote"]) for e in item["evidence"]),
            review_note=item["review_note"],
        )
    return result


def read_lines(path: Path) -> Iterator[dict[str, Any]]:
    # Not splitlines(): it also divides at U+2028, which can occur inside a JSON string.
    with path.open(encoding="utf-8") as file:
        for line in file:
            if line.strip():
                yield json.loads(line)


def write_lines(path: Path, items: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items)
    path.write_text(text, encoding="utf-8")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def prompts_path(split: str) -> Path:
    return WORK / f"prompts-{split}.jsonl"


def pages_path(split: str) -> Path:
    return WORK / f"judge-pages-{split}.json"


def frozen_files() -> dict[str, Path]:
    files = {
        "questions": QUESTIONS,
        "references": REFERENCES,
        "experiment": EXPERIMENT,
        "instructions": HERE / "prompt.py",
        "references-original": HERE / "versions" / "references-v1.jsonl",
        "reference-changes": HERE / "versions" / "changes-v2.json",
        "review-sheet": HERE / "review" / "reference_review.csv",
        "review-status": STATUS,
    }
    for split in SPLITS:
        files[f"prompts-{split}"] = prompts_path(split)
        files[f"judge-pages-{split}"] = pages_path(split)
    return files


def review_counts() -> dict[str, int]:
    """How many references a person has decided on, and how many nobody has checked."""
    states = [item["status"] for item in json.loads(STATUS.read_text(encoding="utf-8")).values()]
    return {state: states.count(state) for state in (HUMAN, NOBODY)}


def freeze(*, reviewed_by: str | None) -> dict[str, Any]:
    content = {
        "reviewed_by": reviewed_by,
        # The name covers these references only, not all of them.
        "references": review_counts() if reviewed_by else {},
        "sha256": {name: digest(path.read_bytes()) for name, path in frozen_files().items()},
    }
    FREEZE.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
    return content


def verify_freeze(path: Path = FREEZE) -> dict[str, Any]:
    if not path.is_file():
        raise SystemExit("Nothing is frozen. Run `python -m answers freeze` first.")
    content: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    files = frozen_files()
    changed = [
        name
        for name, expected in content["sha256"].items()
        if not files[name].is_file() or digest(files[name].read_bytes()) != expected
    ]
    if changed:
        raise SystemExit(f"Changed since the freeze: {', '.join(changed)}.")
    return content
