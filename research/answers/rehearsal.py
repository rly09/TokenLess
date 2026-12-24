"""Local functions in place of the two models. They test the pipeline and measure nothing."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from answers.data import CORRECTIONS, QUESTIONS, load_references
from answers.providers import Request
from retrieval.metrics import load_questions, normalize

_MARK = re.compile(r"\[p\. (\d+)\]")


def answerer() -> Callable[[Request], dict[str, Any]]:
    """Copies the reference if the prompt holds the evidence, and declines otherwise."""
    references = load_references()
    questions = {q.text: q for q in load_questions(QUESTIONS, CORRECTIONS)}

    def respond(request: Request) -> dict[str, Any]:
        body, _, text = request.user.rpartition("\n\nQuestion: ")
        question = questions[text]
        reference = references[question.id]
        parts = _MARK.split(body)
        pages: dict[int, str] = {}
        for number, content in zip(map(int, parts[1::2]), parts[2::2], strict=True):
            pages[number] = pages.get(number, "") + normalize(content)
        if question.evidence and len(question.groups_found(pages)) == len(question.evidence):
            return {"found": True, "answer": reference.answer, "pages": list(reference.pages)}
        return {"found": False, "answer": "The document does not say this.", "pages": []}

    return respond


def judge(request: Request) -> dict[str, Any]:
    """Every fact is stated if the answer is the reference, else missing."""

    def part(name: str) -> str:
        found = re.search(rf"<{name}>\n(.*?)\n</{name}>", request.user, re.DOTALL)
        return found[1] if found else ""

    facts = len(re.findall(r"^\d+\. ", part("facts"), re.MULTILINE))
    answer = part("answer_to_check")
    declines = "The document does not say this." in answer
    verdict = "missing" if declines else "stated"
    return {
        "facts": [{"fact": number, "verdict": verdict} for number in range(1, facts + 1)],
        "unsupported": [],
        "declines": declines,
        "reason": "rehearsal",
    }
