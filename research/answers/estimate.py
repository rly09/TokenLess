"""What a stage would send, to whom, and what it would cost. Sends nothing."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

from answers.data import HERE, QUESTIONS, SPLITS, load_references
from answers.gate import PRICES, Price, load_price
from answers.run import Item, answer_items, judge_items, settings
from retrieval.metrics import load_questions
from tokenless_core.tokenizers import TiktokenCounter

CORPORA = (
    HERE.parent / "validation" / "corpus.json",
    HERE.parent / "layout" / "evaluation_corpus.json",
)
# Output tokens for each request, with reasoning. Assumptions, to be replaced by the pilot.
CASES = {
    "low": {"answer_output": 500, "judge_output": 400, "claude_factor": 1.0, "gpt_factor": 1.0},
    "expected": {
        "answer_output": 1200,
        "judge_output": 800,
        "claude_factor": 1.2,
        "gpt_factor": 1.0,
    },
    "high": {
        "answer_output": 3000,
        "judge_output": 2000,
        "claude_factor": 1.5,
        "gpt_factor": 1.15,
    },
}


def stand_in_answers(split: str) -> list[dict[str, Any]]:
    """The reference in place of each answer, to build judge messages of a realistic size."""
    references = load_references()
    return [
        {
            **about,
            "reply": {
                "key": request.key,
                "status": "ok",
                "content": {
                    "found": references[about["question"]].answerable,
                    "answer": references[about["question"]].answer,
                    "pages": list(references[about["question"]].pages),
                },
            },
        }
        for request, about in answer_items(split)
    ]


def _tokens(items: Sequence[Item], counter: TiktokenCounter) -> int:
    known: dict[str, int] = {}
    total = 0
    for request, about in items:
        if "tokens" not in about and request.user not in known:
            known[request.user] = counter.count(request.user)
        total += about.get("tokens") or known[request.user]
        total += counter.count(request.system)
    return total


def documents_table(names: Sequence[str]) -> list[dict[str, str]]:
    entries = {}
    for path in CORPORA:
        for entry in json.loads(path.read_text(encoding="utf-8"))["documents"]:
            entries[entry.get("name") or entry.get("id")] = entry
    return [
        {
            "document": name,
            "license": str(entries.get(name, {}).get("license", "see corpus.json")),
            "source": str(entries.get(name, {}).get("url", "")),
        }
        for name in sorted(names)
    ]


def estimate(counter: TiktokenCounter) -> dict[str, Any]:
    config = settings()
    answer_price = load_price(config["answer_model"]["model"])
    judge_price = load_price(config["judge_model"]["model"])
    documents = {
        split: sorted({q.document for q in load_questions(QUESTIONS) if q.split == split})
        for split in SPLITS
    }
    stages: dict[str, dict[str, Any]] = {}
    for split in SPLITS:
        items = answer_items(split)
        judge = judge_items(split, stand_in_answers(split))
        by_arm: defaultdict[str, int] = defaultdict(int)
        for _, about in items:
            by_arm[about["arm"]] += about["tokens"]
        shortest = min(len(r.user) / about["tokens"] for r, about in items)
        stages[split] = {
            "answers": {
                "provider": config["answer_model"]["provider"],
                "model": config["answer_model"]["model"],
                "requests": len(items),
                "input_tokens_local_count": _tokens(items, counter),
                "input_tokens_by_arm": dict(by_arm),
                "smallest_characters_per_token": round(shortest, 2),
                "sends": "The complete extracted text of every document, the questions, and the "
                "instructions. Not the reference answers.",
            },
            "judge": {
                "provider": config["judge_model"]["provider"],
                "model": config["judge_model"]["model"],
                "requests": len(judge),
                "input_tokens_local_count": _tokens(judge, counter),
                "sends": "The questions, the reference answers and their facts, the answers of the "
                "first model, and the text of up to 6 pages for each answer.",
            },
            "questions": len({about["question"] for _, about in items}),
            "documents": documents_table(documents[split]),
        }
        stages[split]["usd"] = {
            case: _cost(stages[split], values, answer_price, judge_price)
            for case, values in CASES.items()
        }
    prices = json.loads(PRICES.read_text(encoding="utf-8"))
    return {
        "prices_checked": prices["checked"],
        "price_sources": prices["sources"],
        "assumptions": CASES,
        "stages": stages,
        "total_usd": {
            case: round(sum(stages[s]["usd"][case]["total"] for s in SPLITS), 2) for case in CASES
        },
    }


def _cost(
    stage: dict[str, Any], case: dict[str, float], answer: Price, judge: Price
) -> dict[str, float]:
    """The judge runs as a batch. No discount for cached input is assumed."""
    first, second = stage["answers"], stage["judge"]
    answers = (
        first["input_tokens_local_count"] * case["gpt_factor"] * answer.input
        + first["requests"] * case["answer_output"] * answer.output
    ) / 1e6
    judging = (
        (
            second["input_tokens_local_count"] * case["claude_factor"] * judge.input
            + second["requests"] * case["judge_output"] * judge.output
        )
        * judge.batch_factor
        / 1e6
    )
    return {
        "answers": round(answers, 2),
        "judge": round(judging, 2),
        "total": round(answers + judging, 2),
    }
