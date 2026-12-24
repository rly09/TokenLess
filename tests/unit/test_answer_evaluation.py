"""The answer quality evaluation: references, grading, statistics, and the gate before any call."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from answers import data as answer_data
from answers import gate, report
from answers.data import QUESTIONS, Reference, digest, load_references
from answers.gate import NotApproved, Price, SpendLimit, SpendLimitReached
from answers.grade import grade, numbers_present, quantities
from answers.prompt import ANSWER_SCHEMA, judge_message, judge_pages
from answers.providers import (
    LocalProvider,
    Reply,
    Request,
    Usage,
    anthropic_body,
    anthropic_reply,
    openai_body,
    openai_reply,
)
from answers.review import draw_sample, review_status, status_of_references
from answers.run import Item, Log, send, send_batch
from answers.stats import compare, exact_bound, sample_note
from answers.versions import CHANGES, ORIGINAL, apply_changes, load_changes, reviewed_references
from helpers import REPO_ROOT
from retrieval.metrics import load_questions

REFERENCES = load_references()
ALL = load_questions(QUESTIONS)
PRICE = Price(input=2.0, cached_input=0.1, output=10.0, batch_factor=0.5)
REQUEST = Request("k", "m", "system", "user", ANSWER_SCHEMA, "medium", 1000)
CONTENT = {"found": True, "answer": "It is 9 years.", "pages": [14]}


def reply(content: dict[str, Any] | None, status: str = "ok", key: str = "k") -> dict[str, Any]:
    usage = Usage(100, 0, 0, 10, None)
    return Reply(key, status, content, "", usage, 1.0, "m", "id").to_dict()


def answer(content: dict[str, Any] | None, status: str = "ok") -> dict[str, Any]:
    return {"reply": reply(content, status), "shown_pages": [14]}


def judgement(verdicts: Sequence[str], **other: Any) -> dict[str, Any]:  # noqa: ANN401
    facts = [{"fact": n, "verdict": v} for n, v in enumerate(verdicts, 1)]
    content = {"facts": facts, "unsupported": [], "declines": False, "reason": "", **other}
    return {"reply": reply(content)}


REFERENCE = Reference(
    "q", True, "9 years", ("9 years",), ("under ADS",), (("9",),), (14,), ((14, "x"),), ""
)


# References


def test_every_question_has_one_reference() -> None:
    assert set(REFERENCES) == {q.id for q in ALL}
    for question in ALL:
        reference = REFERENCES[question.id]
        assert reference.answerable == question.answerable
        assert reference.required
        assert bool(reference.pages) == question.answerable
        assert {page for page, _ in reference.evidence} <= set(reference.pages)
        for _, quote in reference.evidence:
            assert len(quote.split()) < 15  # a pointer, not a copy of the source


def test_every_reference_passes_its_own_number_check() -> None:
    for reference in REFERENCES.values():
        assert numbers_present(reference.answer, reference.numbers) in (True, None), reference.id


def test_the_committed_freeze_matches_the_committed_inputs() -> None:
    frozen = json.loads(answer_data.FREEZE.read_text(encoding="utf-8"))["sha256"]
    files = answer_data.frozen_files()
    for name in (name for name in files if not name.startswith(("prompts-", "judge-pages-"))):
        assert frozen[name] == digest(files[name].read_bytes()), f"{name} changed after the freeze"


def test_the_references_are_version_1_plus_the_recorded_changes() -> None:
    original = "2041749a04469d103ee92b7d9fc0568f245aa7122eff2e3a60858c7cef9dac5f"
    assert digest(ORIGINAL.read_bytes()) == original
    assert reviewed_references() == list(answer_data.read_lines(answer_data.REFERENCES))
    changes = load_changes(CHANGES)
    assert all(change["reason"] and change["authority"] for change in changes)
    assert {change["field"] for change in changes}.isdisjoint({"id", "answerable", "pages"})
    with pytest.raises(ValueError, match="old value"):
        apply_changes([{"id": "a", "answer": "x"}], [{"id": "a", "field": "answer", "before": "y"}])


def test_unreviewed_references_are_not_called_reviewed() -> None:
    states = status_of_references()
    assert states == json.loads(answer_data.STATUS.read_text(encoding="utf-8"))
    assert set(states) == set(REFERENCES)
    assert answer_data.review_counts() == {"human-reviewed": 51, "not-reviewed": 92}
    frozen = json.loads(answer_data.FREEZE.read_text(encoding="utf-8"))
    assert frozen["references"] == answer_data.review_counts()
    # Changed on the reviewer's instruction, but never reviewed as a whole.
    changed = {k for k, v in states.items() if v["changed_since_version_1"] and not v["decision"]}
    assert changed == {"bea-gdp-2024q1-01", "bea-gdp-2024q1-03"}


def test_the_corrected_exponent_is_accepted_and_the_damaged_one_is_not() -> None:
    numbers = REFERENCES["nbs-sp330-04"].numbers
    assert numbers_present("1 × 10⁻⁶", numbers)
    assert numbers_present("1 in 10⁶", numbers)
    assert not numbers_present("1 in 106", numbers)


def test_a_change_after_the_freeze_is_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "references.jsonl"
    source.write_text("first")
    monkeypatch.setattr(answer_data, "FREEZE", tmp_path / "freeze.json")
    monkeypatch.setattr(answer_data, "frozen_files", lambda: {"references": source})
    answer_data.freeze(reviewed_by=None)
    assert answer_data.verify_freeze(tmp_path / "freeze.json")["reviewed_by"] is None
    source.write_text("second")
    with pytest.raises(SystemExit, match="references"):
        answer_data.verify_freeze(tmp_path / "freeze.json")


def test_the_test_run_needs_a_reviewer(monkeypatch: pytest.MonkeyPatch) -> None:
    from answers import __main__ as command

    with pytest.raises(NotApproved, match="needs --live"):
        command.run("test", "answers", live=False, workers=1)
    monkeypatch.setattr(answer_data, "verify_freeze", lambda: {"reviewed_by": None})
    with pytest.raises(NotApproved, match="human has reviewed"):
        command.run("test", "answers", live=True, workers=1)


# Grading without a model


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("$1.9 billion", 1.9e9),
        ("$87,598 million", 87_598e6),
        ("9 192 631 770 periods", 9_192_631_770),
        ("10⁻²", 0.01),
        ("10^-2", 0.01),
        ("1 in 10⁶", 1e6),
        ("σ=.9 is best", 0.9),
        ("Forty-seven percent", 47),
        ("the 180th day", 180),
        ("0.283c", 0.283),
        ("−15 dB", 15),
    ],
)
def test_quantities(text: str, value: float) -> None:
    assert any(abs(found - value) < 1e-9 * max(1, value) for found in quantities(text))


def test_number_check() -> None:
    assert numbers_present("It costs 5.", (("5",),))
    assert not numbers_present("It costs 50.", (("5",),))
    assert numbers_present("about $1.6 billion", (("1615 million", "1.6 billion"),))
    assert not numbers_present("6.3%", (("6.3%",), ("21.6%",)))
    assert numbers_present("no number needed", ()) is None


def test_a_missing_required_fact_is_wrong_and_a_missing_detail_is_incomplete() -> None:
    good = grade(REFERENCE, answer(CONTENT), judgement(["stated", "missing"]))
    assert (good["correct"], good["completeness"], good["qualifiers"]) == (1, 0.5, 0)
    assert good["numbers"] == good["cites_reference_page"] == good["cites_only_shown_pages"] == 1
    assert grade(REFERENCE, answer(CONTENT), judgement(["missing", "stated"]))["correct"] == 0
    wrong = grade(REFERENCE, answer(CONTENT), judgement(["stated", "contradicted"]))
    assert (wrong["correct"], wrong["contradicts"]) == (0, 1)


def test_what_was_not_measured_is_none_and_not_zero() -> None:
    assert grade(REFERENCE, answer(CONTENT), None)["correct"] is None
    assert grade(REFERENCE, answer(CONTENT), judgement(["stated"]))["correct"] is None  # one absent
    assert set(grade(REFERENCE, answer(None, "error: Timeout"), None).values()) == {None}
    assert grade(REFERENCE, answer(None, "refusal"), None)["correct"] == 0  # a result for the user


def test_an_unanswerable_question_needs_a_clear_refusal() -> None:
    reference = replace(REFERENCE, answerable=False, qualifiers=(), pages=(), numbers=())
    content = {"found": False, "answer": "Not in the document.", "pages": []}
    declined = judgement(["stated"], declines=True)
    invented = judgement(["stated"], declines=True, unsupported=["a claim"])
    assert grade(reference, answer(content), declined)["correct"] == 1
    assert grade(reference, answer(content), invented)["correct"] == 0
    assert grade(reference, answer(CONTENT), judgement(["missing"]))["correct"] == 0


def test_a_page_that_was_not_shown_is_found() -> None:
    content = {**CONTENT, "answer": "9 years [p. 99]"}
    assert grade(REFERENCE, answer(content), None)["cites_only_shown_pages"] == 0


# Judge


def test_the_judge_does_not_learn_the_method() -> None:
    message = judge_message("Q?", REFERENCE, {**CONTENT, "found": True}, {14: "text"})
    assert "1. 9 years\n2. under ADS" in message
    for word in ("bm25", "hybrid", "semantic", "truncat", "full_text", "TokenLess"):
        assert word not in message
    assert judge_pages(REFERENCE, [3, 14, 500], 20) == [14, 3]


# Statistics


def test_exact_bounds() -> None:
    assert exact_bound(0, 92, upper=True) == pytest.approx(1 - 0.025 ** (1 / 92))
    assert exact_bound(5, 10, upper=True) == pytest.approx(0.8129, abs=1e-4)
    assert exact_bound(5, 10, upper=False) == pytest.approx(0.1871, abs=1e-4)
    assert exact_bound(10, 10, upper=True) == 1
    assert exact_bound(0, 10, upper=False) == 0


def test_no_difference_in_a_small_sample_proves_nothing() -> None:
    """The bootstrap interval has no width here. It must not decide alone."""
    result = compare({f"d{n}": [0.0] * 4 for n in range(5)}, 0.05)
    assert result.low == result.high == 0
    assert result.conclusion.startswith("inconclusive")
    assert "cannot be estimated" in sample_note(result, 0.05)


def test_two_losses_in_92_questions_do_not_reach_the_margin() -> None:
    groups = {f"d{n}": [0.0] * 6 for n in range(14)} | {"x": [-1.0, 0, 0, 0], "y": [-1.0, 0, 0, 0]}
    result = compare(groups, 0.05)
    assert result.questions == 92
    assert (result.worse, result.better) == (2, 0)
    assert -0.05 < result.difference < 0
    assert result.conclusion.startswith("inconclusive")


def test_a_large_clear_sample_is_still_not_called_proof() -> None:
    result = compare({f"d{n}": [0.0] * 10 for n in range(40)}, 0.05)
    assert "not proof" in result.conclusion
    assert compare({f"d{n}": [-1.0, 0.0] for n in range(40)}, 0.05).conclusion.startswith("worse")


# Providers, without their SDKs


def test_openai_translation() -> None:
    body = openai_body(REQUEST)
    assert body["store"] is False
    assert body["prompt_cache_options"] == {"mode": "explicit"}  # no paid cache writes
    data = {
        "id": "r",
        "model": "m",
        "status": "completed",
        "output": [
            {
                "type": "message",
                "content": [{"type": "output_text", "text": json.dumps(CONTENT)}],
            }
        ],
        "usage": {
            "input_tokens": 9,
            "input_tokens_details": {"cached_tokens": 4, "cache_write_tokens": 2},
            "output_tokens": 5,
            "output_tokens_details": {"reasoning_tokens": 3},
        },
    }
    found = openai_reply(REQUEST, data, 1.0)
    assert (found.status, found.content) == ("ok", CONTENT)
    assert found.usage == Usage(9, 4, 2, 5, 3)
    cut = {**data, "status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}
    assert openai_reply(REQUEST, cut, 1.0).status == "max_output_tokens"
    refusal = {**data, "output": [{"type": "message", "content": [{"type": "refusal"}]}]}
    assert openai_reply(REQUEST, refusal, 1.0).status == "refusal"


@pytest.mark.parametrize("reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_anthropic_translation(reason: str) -> None:
    body = anthropic_body(REQUEST)
    assert not {"temperature", "thinking", "top_p"} & body.keys()
    data: dict[str, Any] = {
        "content": [{"type": "text", "text": json.dumps(CONTENT)}],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 9, "cache_read_input_tokens": 4, "output_tokens": 5},
    }
    found = anthropic_reply(REQUEST, data, 1.0)
    assert (found.status, found.content) == ("ok", CONTENT)
    assert found.usage == Usage(13, 4, 0, 5, None)
    stopped = anthropic_reply(REQUEST, {**data, "stop_reason": reason}, 1.0)
    assert (stopped.status, stopped.content) == (reason, None)


def test_output_that_does_not_match_the_schema_is_not_used() -> None:
    data: dict[str, Any] = {"status": "completed", "output": [], "usage": None}
    assert openai_reply(REQUEST, data, 1.0).status == "invalid_output"


def test_no_sdk_is_loaded_before_a_live_provider_is_created() -> None:
    code = (
        "import sys, answers.__main__, answers.gate, answers.run\n"
        "assert not {'openai', 'anthropic', 'tokenless_core'} & set(sys.modules)"
    )
    subprocess.run(  # noqa: S603 - fixed command
        [sys.executable, "-c", code], cwd=REPO_ROOT / "research", check=True, timeout=60
    )


def test_no_key_and_no_approval_is_in_the_repository() -> None:
    folder = REPO_ROOT / "research" / "answers"
    for path in folder.rglob("*"):
        if path.is_file() and path.suffix in {".py", ".json", ".jsonl", ".md", ".csv"}:
            assert not re.search(r"\bsk-[A-Za-z0-9_-]{16,}", path.read_text(encoding="utf-8"))


# The gate


def approval(tmp_path: Path, **changes: object) -> Path:
    entry = {
        "approved_by": "test",
        "date": "2026-01-01",
        "stage": "development-answers",
        "provider": "openai",
        "model": "m",
        "requests": 1,
        "requests_sha256": gate.requests_digest([REQUEST]),
        "max_usd": 1,
        **changes,
    }
    path = tmp_path / "approval.json"
    path.write_text(json.dumps([entry]))
    return path


def check(path: Path, request: Request = REQUEST) -> dict[str, Any]:
    return gate.load_approval("development-answers", "openai", [request], path)


def test_nothing_is_sent_without_an_approval(tmp_path: Path) -> None:
    with pytest.raises(NotApproved, match="does not exist"):
        check(tmp_path / "missing.json")
    with pytest.raises(NotApproved, match="not approved"):
        check(approval(tmp_path, stage="test-answers"))
    with pytest.raises(NotApproved, match="spending limit"):
        check(approval(tmp_path, max_usd=0))
    assert check(approval(tmp_path))["max_usd"] == 1


@pytest.mark.parametrize(
    "change", [{"user": "other text"}, {"system": "x"}, {"model": "n"}, {"effort": "high"}]
)
def test_an_approval_covers_only_the_exact_requests(tmp_path: Path, change: dict[str, str]) -> None:
    with pytest.raises(NotApproved, match="differ from the approval"):
        check(approval(tmp_path), replace(REQUEST, **change))  # type: ignore[arg-type]


def test_a_key_comes_only_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    from answers.providers import api_key

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="OPENAI_API_KEY"):
        api_key("OPENAI_API_KEY")


def test_cost_uses_the_reported_usage() -> None:
    found = Reply("k", "ok", {}, "", Usage(1_000_000, 500_000, 0, 100_000, None), 1, "m", "i")
    assert PRICE.cost(found) == pytest.approx(1.0 + 0.05 + 1.0)
    assert PRICE.cost(replace(found, batch=True)) == pytest.approx(1.025)
    assert PRICE.ceiling(REQUEST) > PRICE.cost(replace(found, usage=Usage(10, 0, 0, 1000, None)))


def items(count: int) -> list[Item]:
    return [(replace(REQUEST, key=f"k{n}"), {"question": f"q{n}"}) for n in range(count)]


class Paid(LocalProvider):
    def complete(self, request: Request) -> Reply:
        return replace(super().complete(request), usage=Usage(0, 0, 0, 1000, None))


def test_the_run_stops_before_the_limit_and_continues_later(tmp_path: Path) -> None:
    provider = Paid(lambda _: CONTENT)  # 0.01 dollars each
    log = Log(tmp_path / "log.jsonl")
    assert not send(items(10), provider, log, SpendLimit(0.05, PRICE))
    sent = len(log.entries)
    assert 0 < sent < 10
    again = Log(tmp_path / "log.jsonl")
    assert send(items(10), provider, again, SpendLimit(1, PRICE))
    assert len(again.entries) == 10  # nothing was sent twice


def test_an_error_is_tried_again_and_a_refusal_is_not(tmp_path: Path) -> None:
    log = Log(tmp_path / "log.jsonl")
    for key, status in (("k0", "error: Timeout"), ("k1", "refusal")):
        log.add({}, Reply(key, status, None, "", None, None, None, None))
    assert log.done() == {"k1"}


def test_a_failed_request_keeps_its_reservation() -> None:
    limit = SpendLimit(1, PRICE)
    amount = limit.reserve(REQUEST)
    limit.settle(amount, Reply("k", "error: Timeout", None, "", None, None, None, None))
    assert limit.spent == amount


class Batches:
    def __init__(self) -> None:
        self.sizes: list[int] = []
        self._sent: list[Request] = []

    def expect(self, requests: Iterable[Request]) -> None:
        self.known = {request.key for request in requests}

    def submit(self, requests: Sequence[Request]) -> str:
        self.sizes.append(len(requests))
        self._sent = list(requests)
        return "batch"

    def collect(self, batch_id: str) -> list[Reply] | None:
        usage = Usage(0, 0, 0, 10, None)
        return [
            Reply(r.key, "ok", CONTENT, "", usage, None, "m", "i", batch=True) for r in self._sent
        ]


def test_a_batch_never_exceeds_the_limit(tmp_path: Path) -> None:
    ceiling = PRICE.ceiling(REQUEST, batch=True)
    provider, log = Batches(), Log(tmp_path / "log.jsonl")
    assert send_batch(items(7), provider, log, SpendLimit(3.5 * ceiling, PRICE))
    assert max(provider.sizes) <= 3
    assert sum(provider.sizes) == len(log.entries) == 7
    assert not (tmp_path / "log.batch").exists()
    empty = Log(tmp_path / "other.jsonl")
    assert not send_batch(items(1), provider, empty, SpendLimit(ceiling / 2, PRICE))
    with pytest.raises(SpendLimitReached):
        SpendLimit(ceiling / 2, PRICE).reserve(REQUEST)


# Review and report


def test_the_review_sample_covers_every_type() -> None:
    questions = [q for q in ALL if q.split == "test"]
    sample = draw_sample(questions)
    assert len(sample) == len({q.id for q in sample}) == 30
    assert {q.type for q in sample} == {q.type for q in questions}
    assert sample == draw_sample(questions)


def test_a_review_with_open_decisions_is_not_accepted(tmp_path: Path) -> None:
    sheet = tmp_path / "sheet.csv"
    sheet.write_text("id,part,decision,comment\na,sample,accept,\nb,sample,,\nc,flagged,,\n")
    with pytest.raises(SystemExit, match="1 of 2"):
        review_status(sheet)
    sheet.write_text("id,part,decision,comment\na,sample,accept,\nb,sample,correct,x\n")
    assert review_status(sheet)["not_accepted"] == 1


def test_the_report_marks_simulated_and_unmeasured_values() -> None:
    entry = {**answer(CONTENT), "question": "q", "document": "d", "arm": "full_text", "run": 1}
    entry["tokens"] = 100
    prices = {"answer": PRICE, "judge": PRICE}
    rows = report.rows([entry], [], {"q": REFERENCE}, {"q": "table"}, prices)
    text = report.summarize(rows, ["full_text", "hybrid"], 0.05, simulated=True)
    assert text.startswith("**SIMULATED.")
    assert "| Correct | unmeasured | unmeasured |" in text
    assert "SIMULATED" not in report.summarize(rows, ["full_text"], 0.05, simulated=False)
