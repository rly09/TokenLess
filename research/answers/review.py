"""Sheets for a human: 30 reference answers before the evaluation, and a blind grading later."""

from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from answers.data import (
    CACHE,
    HERE,
    HUMAN,
    NOBODY,
    QUESTIONS,
    ROOT,
    STATUS,
    Reference,
    load_references,
)
from answers.stats import exact_bound
from answers.versions import load_changes
from retrieval.metrics import Question, load_questions

REVIEW = HERE / "review"
SHEET = REVIEW / "reference_review.csv"
READABLE = REVIEW / "reference_review.md"
SAMPLE = 30
SEED = 20261223
DECISIONS = ("accept", "correct", "reject")
GRADES = ("correct", "incorrect")


def draw_sample(questions: Sequence[Question], size: int = SAMPLE) -> list[Question]:
    """Random within each question type, with a share for each type and at least one of it."""
    chooser = random.Random(SEED)  # noqa: S311 - reproducible sample
    kinds: defaultdict[str, list[Question]] = defaultdict(list)
    for question in questions:
        kinds[question.type].append(question)
    exact = {kind: size * len(qs) / len(questions) for kind, qs in kinds.items()}
    shares = {kind: max(1, int(value)) for kind, value in exact.items()}
    for kind in sorted(kinds, key=lambda k: shares[k] - exact[k]):
        if sum(shares.values()) >= size:
            break
        shares[kind] += 1
    chosen = [q for kind in sorted(kinds) for q in chooser.sample(kinds[kind], shares[kind])]
    return sorted(chosen, key=lambda q: q.id)


def write_reference_sheets() -> tuple[int, int]:
    references = load_references()
    questions = load_questions(QUESTIONS)
    sample = draw_sample([q for q in questions if q.split == "test"])
    chosen = {q.id for q in sample}
    flagged = [q for q in questions if references[q.id].review_note and q.id not in chosen]
    REVIEW.mkdir(exist_ok=True)
    with SHEET.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "id",
                "part",
                "decision (accept / correct / reject)",
                "your correction or comment",
                "question",
                "draft answer",
                "required facts",
                "conditions and details",
                "pages in the PDF",
                "evidence",
                "note from the author",
                "file",
            ]
        )
        for part, group in (("sample", sample), ("flagged", flagged)):
            for question in group:
                writer.writerow(_line(question, references[question.id], part))
    lines = [
        "# Review of the draft reference answers",
        "",
        "Write your decisions in [reference_review.csv](reference_review.csv). Open the PDF, not "
        "a TokenLess output, to check an answer. Page numbers count from the start of the file.",
        "",
        "For each answer: is it right, is each required fact really required, and is a condition "
        "missing?",
        "",
        f"## Random sample ({len(sample)} test questions)",
        "",
    ]
    for question in sample:
        lines += _readable(question, references[question.id])
    lines += [
        f"## Flagged by the author ({len(flagged)} more questions, not part of the sample)",
        "",
    ]
    for question in flagged:
        lines += _readable(question, references[question.id])
    READABLE.write_text("\n".join(lines), encoding="utf-8")
    return len(sample), len(flagged)


def _file(question: Question) -> str:
    path = next((CACHE / "corpus").rglob(f"{question.document}.pdf"))
    return str(path.relative_to(ROOT))


def _evidence(reference: Reference) -> str:
    return "; ".join(f'p. {page}: "{quote}"' for page, quote in reference.evidence)


def _line(question: Question, reference: Reference, part: str) -> list[str]:
    return [
        question.id,
        part,
        "",
        "",
        question.text,
        reference.answer,
        "; ".join(reference.required),
        "; ".join(reference.qualifiers),
        ", ".join(map(str, reference.pages)),
        _evidence(reference),
        reference.review_note,
        _file(question),
    ]


def _readable(question: Question, reference: Reference) -> list[str]:
    name = _file(question)
    page = reference.pages[0] if reference.pages else 1
    lines = [
        f"### {question.id} ({question.type})",
        "",
        f"**Question:** {question.text}",
        "",
        f"**Draft answer:** {reference.answer}",
        "",
        "Required:",
        "",
        *(f"- {fact}" for fact in reference.required),
        "",
    ]
    if reference.qualifiers:
        lines += ["Conditions and details:", "", *(f"- {f}" for f in reference.qualifiers), ""]
    lines += [f"Source: [{question.document}](../../../{name}#page={page})", ""]
    if reference.evidence:
        lines += [f"Evidence: {_evidence(reference)}", ""]
    if reference.review_note:
        lines += [f"Note: {reference.review_note}", ""]
    return lines


def review_status(path: Path = SHEET) -> dict[str, Any]:
    """Raises if a decision of the sample is missing, so that a freeze cannot claim a review."""
    with path.open(encoding="utf-8", newline="") as file:
        lines = list(csv.reader(file))[1:]
    decisions = {line[0]: line[2].strip().casefold() for line in lines if line[1] == "sample"}
    invalid = sorted(key for key, value in decisions.items() if value not in DECISIONS)
    if invalid:
        raise SystemExit(f"{len(invalid)} of {len(decisions)} questions have no valid decision.")
    wrong = sum(value != "accept" for value in decisions.values())
    return {
        "reviewed": len(decisions),
        "not_accepted": wrong,
        "error_rate_upper_bound": round(exact_bound(wrong, len(decisions), upper=True), 3),
        "changes": [line[:6] for line in lines if line[2].strip().casefold() in DECISIONS[1:]],
    }


def status_of_references() -> dict[str, dict[str, Any]]:
    """Every reference: decided by a person in the sheet, or not. A change alone is no review."""
    with SHEET.open(encoding="utf-8", newline="") as file:
        lines = {line[0]: line for line in list(csv.reader(file))[1:]}
    changed = {change["id"] for change in load_changes()}
    result: dict[str, dict[str, Any]] = {}
    for question in load_questions(QUESTIONS):
        line = lines.get(question.id)
        decision = line[2].strip().casefold() if line else ""
        result[question.id] = {
            "split": question.split,
            "status": HUMAN if decision in DECISIONS else NOBODY,
            "part": line[1] if line else None,
            "decision": decision or None,
            "changed_since_version_1": question.id in changed,
        }
    return result


def write_status() -> None:
    lines = [
        f"{json.dumps(key)}: {json.dumps(value)}" for key, value in status_of_references().items()
    ]
    STATUS.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


def write_grading_sheet(rows: Sequence[dict[str, Any]], folder: Path, size: int = 60) -> None:
    """Answers without the method. The key is a second file, to open after the grading."""
    usable = [r for r in rows if r["status"] == "ok" and r["scores"]["correct"] is not None]
    chooser = random.Random(SEED)  # noqa: S311 - reproducible sample
    # Half of the sample are answers that the judge rejected, if there are enough: errors are rare.
    rejected = [r for r in usable if not r["scores"]["correct"]]
    accepted = [r for r in usable if r["scores"]["correct"]]
    first = chooser.sample(rejected, min(size // 2, len(rejected)))
    chosen = first + chooser.sample(accepted, min(size - len(first), len(accepted)))
    chooser.shuffle(chosen)
    questions = {q.id: q for q in load_questions(QUESTIONS)}
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "grading_sheet.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["number", "grade (correct / incorrect)", "comment", "question", "answer", "pages"]
        )
        for number, row in enumerate(chosen, 1):
            answer = row["answer"]
            pages = ", ".join(map(str, answer["pages"]))
            text = questions[row["question"]].text
            writer.writerow([number, "", "", text, answer["answer"], pages])
    with (folder / "grading_key.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["number", "question", "arm", "run", "judge"])
        for number, row in enumerate(chosen, 1):
            judge = GRADES[0] if row["scores"]["correct"] else GRADES[1]
            writer.writerow([number, row["question"], row["arm"], row["run"], judge])


def agreement(folder: Path) -> dict[str, float | int]:
    """Judge against human: share of equal grades, and Cohen's kappa."""
    human = _column(folder / "grading_sheet.csv", 1)
    judge = _column(folder / "grading_key.csv", 4)
    if any(value not in GRADES for value in human.values()):
        raise SystemExit("Some answers have no valid grade.")
    n = len(human)
    same = sum(human[key] == judge[key] for key in human) / n
    chance = sum(
        (sum(v == grade for v in human.values()) / n)
        * (sum(v == grade for v in judge.values()) / n)
        for grade in GRADES
    )
    kappa = 1.0 if chance == 1 else (same - chance) / (1 - chance)
    return {"answers": n, "agreement": round(same, 3), "kappa": round(kappa, 3)}


def _column(path: Path, position: int) -> dict[str, str]:
    with path.open(encoding="utf-8", newline="") as file:
        return {line[0]: line[position].strip().casefold() for line in list(csv.reader(file))[1:]}
