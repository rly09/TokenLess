"""Turn the logs of a run into tables. What was not measured is written as "unmeasured"."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from answers.data import Reference
from answers.gate import Price
from answers.grade import grade
from answers.providers import Reply, Usage
from answers.stats import average, compare, percentile, sample_note, with_interval

UNMEASURED = "unmeasured"
SIMULATED = (
    "**SIMULATED. No language model produced these answers. The numbers only show that the "
    "pipeline works. They say nothing about answer quality.**"
)
SCORES = {
    "correct": "Correct",
    "completeness": "Completeness",
    "qualifiers": "Conditions and details",
    "numbers": "Needed numbers present",
    "contradicts": "Contradicts the reference",
    "unsupported": "Has an unsupported claim",
    "declines": "Declines to answer",
    "cites_reference_page": "Cites a reference page",
    "cites_only_shown_pages": "Cites only pages it was shown",
}
BASELINE = "full_text"
Row = dict[str, Any]


def rows(
    answers: Sequence[Row],
    judgements: Sequence[Row],
    references: dict[str, Reference],
    types: dict[str, str],
    prices: dict[str, Price],
) -> list[Row]:
    judged = {entry["answer_key"]: entry for entry in judgements}
    result = []
    for entry in answers:
        reply = entry["reply"]
        judgement = judged.get(reply["key"])
        usage = reply["usage"]
        reference = references[entry["question"]]
        result.append(
            {
                "question": entry["question"],
                "document": entry["document"],
                "type": types[entry["question"]],
                "answerable": reference.answerable,
                "arm": entry["arm"],
                "run": entry["run"],
                "status": reply["status"],
                "local_prompt_tokens": entry["tokens"],
                "usage": usage,
                "seconds": reply["seconds"],
                "usd": _cost(reply, prices["answer"]),
                "scores": grade(reference, entry, judgement),
                "answer": reply["content"],
                "judge_status": judgement["reply"]["status"] if judgement else None,
                "judgement": judgement["reply"]["content"] if judgement else None,
                "judge_usd": _cost(judgement["reply"], prices["judge"]) if judgement else None,
            }
        )
    return sorted(result, key=lambda r: (r["question"], r["arm"], r["run"]))


def _cost(reply: Row, price: Price) -> float | None:
    if not reply["usage"]:
        return None
    return price.cost(Reply(**{**reply, "usage": Usage(**reply["usage"])}))


def by_question(found: Sequence[Row], arm: str, score: str) -> dict[tuple[str, str], float]:
    """The mean over runs, so that a repeated run is not counted as a new question."""
    values: defaultdict[tuple[str, str], list[float]] = defaultdict(list)
    for row in found:
        value = row["scores"][score]
        if row["arm"] == arm and value is not None:
            values[row["document"], row["question"]].append(value)
    return {key: sum(v) / len(v) for key, v in values.items()}


def by_document(values: dict[tuple[str, str], float]) -> dict[str, list[float]]:
    result: defaultdict[str, list[float]] = defaultdict(list)
    for (document, _), value in values.items():
        result[document].append(value)
    return dict(result)


def differences(found: Sequence[Row], arm: str, score: str, base: str) -> dict[str, list[float]]:
    """Only questions that both arms have a score for."""
    first, second = by_question(found, arm, score), by_question(found, base, score)
    return by_document({key: first[key] - second[key] for key in first if key in second})


def _shown(value: float | None, form: str = ".3f") -> str:
    return UNMEASURED if value is None else format(value, form)


def _table(head: Sequence[str], lines: Sequence[Sequence[str]]) -> list[str]:
    return [
        "| " + " | ".join(head) + " |",
        "|" + "---|" * len(head),
        *("| " + " | ".join(line) + " |" for line in lines),
        "",
    ]


def summarize(found: list[Row], arms: Sequence[str], margin: float, *, simulated: bool) -> str:
    out = [SIMULATED, ""] if simulated else []
    groups = {
        "answerable questions": [r for r in found if r["answerable"]],
        "questions without an answer in the document": [r for r in found if not r["answerable"]],
    }
    for title, part in groups.items():
        out += [f"## Scores, {title}", ""]
        if not part:
            out += ["No such question in this run.", ""]
            continue
        lines = []
        for score, name in SCORES.items():
            cells = []
            for arm in arms:
                value = with_interval(by_document(by_question(part, arm, score)))
                cells.append(
                    UNMEASURED
                    if value is None
                    else f"{value[0]:.3f} [{value[1]:.2f}, {value[2]:.2f}]"
                )
            if any(cell != UNMEASURED for cell in cells) or score == "correct":
                lines.append([name, *cells])
        out += _table(["Score, mean [95 %]", *arms], lines)

    answerable = groups["answerable questions"]
    out += ["## Paired differences in correct answers, compared with the full text", ""]
    out += [
        f"The margin of {100 * margin:.0f} points is provisional and experimental. A result inside "
        "it is not proof that the quality is equal.",
        "",
    ]
    lines = []
    for arm in arms:
        values = differences(answerable, arm, "correct", BASELINE)
        if arm == BASELINE:
            continue
        if not values:
            lines.append([arm, *[UNMEASURED] * 6])
            continue
        c = compare(values, margin)
        lines.append(
            [
                arm,
                f"{100 * c.difference:+.1f} [{100 * c.low:+.1f}, {100 * c.high:+.1f}]",
                f"{100 * c.cautious_low:+.1f}",
                str(c.better),
                str(c.worse),
                c.conclusion,
                sample_note(c, margin),
            ]
        )
    head = ["Arm", "Points [95 %]", "Cautious low", "Better", "Worse", "Conclusion", "Sample"]
    out += _table(head, lines)

    out += ["## Correct answers by document", ""]
    documents = sorted({r["document"] for r in answerable})
    scores = {arm: by_document(by_question(answerable, arm, "correct")) for arm in arms}
    lines = [
        [name, *(_shown(average(scores[arm].get(name, [])), ".2f") for arm in arms)]
        for name in documents
    ]
    out += _table(["Document", *arms], lines)

    out += ["## Correct answers by question type", ""]
    lines = []
    for kind in sorted({r["type"] for r in found}):
        part = [r for r in found if r["type"] == kind]
        cells = [
            _shown(average(list(by_question(part, arm, "correct").values())), ".2f") for arm in arms
        ]
        lines.append([kind, str(len({r["question"] for r in part})), *cells])
    out += _table(["Type", "n", *arms], lines)

    out += ["## Tokens, time and cost", ""]
    out += [
        "Input tokens and cost use the usage that the provider reported. The local count is an "
        "estimate with another tokenizer.",
        "",
    ]
    lines = []
    for arm in arms:
        part = [r for r in found if r["arm"] == arm]
        used = [r["usage"] for r in part if r["usage"]]
        seconds = [r["seconds"] for r in part if r["seconds"] is not None and r["status"] == "ok"]
        lines.append(
            [
                arm,
                _shown(average([r["local_prompt_tokens"] for r in part]), ",.0f"),
                *(
                    _shown(average([u[name] for u in used]), ",.0f")
                    for name in ("input_tokens", "cached_input_tokens", "output_tokens")
                ),
                f"{percentile(seconds, 0.5):.1f} / {percentile(seconds, 0.95):.1f}"
                if seconds
                else UNMEASURED,
                _shown(average([r["usd"] for r in part]), ".4f"),
            ]
        )
    head = ["Arm", "Local count", "Input", "Cached", "Output", "Seconds, p50 / p95", "USD each"]
    out += _table(head, lines)

    out += ["## Not measured", ""]
    broken = [r for r in found if r["status"] != "ok"]
    unjudged = [r for r in found if r["status"] == "ok" and r["scores"]["correct"] is None]
    out += [
        f"- Answers without a usable reply: {len(broken)} of {len(found)}.",
        f"- Usable answers without a valid judgement: {len(unjudged)}.",
        "",
        "## Failures",
        "",
    ]
    failures = [r for r in found if r["scores"]["correct"] == 0]
    lines = [
        [r["question"], r["arm"], str(r["run"]), r["type"], _reason(r)]
        for r in failures
        if r["arm"] in arms
    ]
    out += _table(["Question", "Arm", "Run", "Type", "Reason"], lines) if lines else ["None.", ""]
    out += ["## The judge accepts, but a needed number is missing", ""]
    lines = [
        [r["question"], r["arm"], str(r["run"]), _shown(r["scores"]["correct"], ".0f")]
        for r in found
        if None not in (r["scores"]["correct"], r["scores"]["numbers"])
        and r["scores"]["correct"] > r["scores"]["numbers"]
    ]
    head = ["Question", "Arm", "Run", "Judge says correct"]
    out += _table(head, lines) if lines else ["None.", ""]
    return "\n".join(out)


def _reason(row: Row) -> str:
    if row["status"] != "ok":
        return str(row["status"])
    scores = row["scores"]
    if scores["contradicts"]:
        return "contradicts the reference"
    if not row["answerable"]:
        return "answered, although the document has no answer"
    if scores["declines"]:
        return "said that the document has no answer"
    return "a required fact is missing"
