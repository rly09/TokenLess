"""Score an answer. The checks here use no model; the judge only labels single facts."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from typing import Any

from answers.data import Reference

_SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
_UNITS = (
    *("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"),
    *("eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen"),
    "nineteen",
)
_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_WORDS = {word: value for value, word in enumerate(_UNITS)} | {
    word: 10 * value for value, word in enumerate(_TENS, 2)
}
_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_POWER = re.compile(r"10(?:\^\{?([-−]?\d+)\}?|([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+))")
_GROUPED = re.compile(r"(?<![\d.])\d{1,3}(?:[ ,\u00a0\u2009\u202f]\d{3})+(?!\d)")
_NUMBER = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?|\.\d+)(?:st|nd|rd|th|x|c|%)?"
    r"(?:[\s-]*(thousand|million|billion|trillion)\b)?"
)
_WORD_NUMBER = re.compile(
    rf"\b({'|'.join(_TENS)})[\s-]({'|'.join(_UNITS[1:10])})\b|\b({'|'.join(_WORDS)})\b"
)


def quantities(text: str) -> set[float]:
    """Every number in a text, without sign and unit. "$1.9 billion" is 1.9e9."""
    text = _POWER.sub(_power, text)
    text = unicodedata.normalize("NFKC", text).casefold()
    text = _GROUPED.sub(lambda match: re.sub(r"\D", "", match[0]), text)
    text = _WORD_NUMBER.sub(_word, text)
    return {float(m[1]) * _SCALES.get(m[2] or "", 1) for m in _NUMBER.finditer(text)}


def _power(match: re.Match[str]) -> str:
    exponent = match[1] or match[2].translate(_SUPERSCRIPTS)
    return f"{10 ** float(exponent.replace('−', '-')):.12f}".rstrip("0").rstrip(".")


def _word(match: re.Match[str]) -> str:
    if match[1]:
        return str(_WORDS[match[1]] + _WORDS[match[2]])
    return str(_WORDS[match[3]])


def numbers_present(answer: str, groups: Sequence[Sequence[str]]) -> bool | None:
    """Whether each needed number is in the answer. None if the reference needs no number.

    A missing number is good evidence of an error. A present number is weak evidence: it could
    belong to something else. So this check is reported beside the judge, not instead of it."""
    if not groups:
        return None
    found = quantities(answer)

    def matches(spelling: str) -> bool:
        wanted = quantities(spelling)
        return bool(wanted) and all(
            any(abs(value - other) <= 1e-9 * max(value, other, 1) for other in found)
            for value in wanted
        )

    return all(any(matches(spelling) for spelling in group) for group in groups)


def cited_pages(content: dict[str, Any]) -> list[int]:
    """The list of the model, and page marks that it wrote into the answer."""
    marks = [int(number) for number in re.findall(r"\[p\. ?(\d+)\]", content["answer"])]
    return list(dict.fromkeys([*content["pages"], *marks]))


def grade(
    reference: Reference,
    answer: dict[str, Any],
    judgement: dict[str, Any] | None,
) -> dict[str, Any]:
    """Scores from 0 to 1. None means unmeasured or not applicable, never zero."""
    result: dict[str, Any] = dict.fromkeys(
        (
            "correct",
            "completeness",
            "qualifiers",
            "contradicts",
            "unsupported",
            "declines",
            "numbers",
            "cites_reference_page",
            "cites_only_shown_pages",
        )
    )
    reply = answer["reply"]
    if reply["status"] != "ok":
        if reply["status"].startswith("error"):
            return result  # no answer was produced: unmeasured
        return {**result, "correct": 0.0}  # refused or cut: the user has no answer
    content = reply["content"]
    pages = cited_pages(content)
    result["declines"] = float(not content["found"])
    if reference.answerable:
        present = numbers_present(content["answer"], reference.numbers)
        result["numbers"] = None if present is None else float(present)
        result["cites_reference_page"] = float(bool(set(pages) & set(reference.pages)))
    if pages:
        result["cites_only_shown_pages"] = float(set(pages) <= set(answer["shown_pages"]))
    labels = _labels(reference, judgement)
    if judgement is None or labels is None:
        return result
    verdict = judgement["reply"]["content"]
    result["unsupported"] = float(bool(verdict["unsupported"]))
    if not reference.answerable:
        result["declines"] = float(verdict["declines"])
        result["correct"] = float(verdict["declines"] and not verdict["unsupported"])
        return result
    count = len(reference.required)
    result["contradicts"] = float("contradicted" in labels)
    result["correct"] = float(
        all(label == "stated" for label in labels[:count]) and "contradicted" not in labels
    )
    result["completeness"] = labels.count("stated") / len(labels)
    if reference.qualifiers:
        result["qualifiers"] = labels[count:].count("stated") / len(reference.qualifiers)
    return result


def _labels(reference: Reference, judgement: dict[str, Any] | None) -> list[str] | None:
    """The verdict of every fact in order, or None if the judge did not label each one once."""
    if judgement is None or judgement["reply"]["status"] != "ok":
        return None
    given = judgement["reply"]["content"]["facts"]
    wanted = range(1, len(reference.required) + len(reference.qualifiers) + 1)
    if sorted(item["fact"] for item in given) != list(wanted):
        return None
    return [item["verdict"] for item in sorted(given, key=lambda item: item["fact"])]
