"""Seeded synthetic prose, original to this repository, so fixtures carry no license risk."""

from __future__ import annotations

import random

_SUBJECTS = [
    "the calibration procedure",
    "each participating laboratory",
    "the revised configuration",
    "our baseline estimator",
    "the secondary cooling loop",
    "a randomly selected subset",
    "the documentation team",
    "every archived measurement",
    "the evaluation protocol",
    "the regional monitoring network",
    "an independent reviewer",
    "the proposed representation",
]
_VERBS = [
    "did not exceed",
    "remained within",
    "was compared against",
    "consistently approached",
    "failed to reproduce",
    "was limited to",
    "improved upon",
    "deviated from",
]
_OBJECTS = [
    "the threshold of {n} units",
    "a tolerance of {d} percent",
    "the interval reported in {y}",
    "{n} independent observations",
    "the specification issued on {day} March {y}",
    "a median latency of {d} ms",
    "the documented transformation of {n} records",
    "a relative humidity of {d} percent",
]
_TAILS = [
    "",
    ", except when the sensor was recalibrated",
    " unless the operator intervened",
    ", although only {n} trials were completed",
    " under controlled conditions",
    ", which contradicts the earlier evaluation",
    " and no correction was applied",
    ", provided that the temperature stayed below {d} degrees",
]
_OPENERS = ["", "", "", "However, ", "In contrast, ", "By design, ", "After {n} hours, "]


class Prose:
    def __init__(self, seed: int) -> None:
        self._random = random.Random(seed)  # noqa: S311 - reproducible fixtures, not security

    def sentence(self) -> str:
        pick = self._random.choice
        template = pick(_OPENERS) + pick(_SUBJECTS) + " " + pick(_VERBS) + " " + pick(_OBJECTS)
        text = (template + pick(_TAILS) + ".").format(
            n=self._random.randint(3, 980),
            d=f"{self._random.uniform(0.1, 60):.2f}",
            y=self._random.randint(1998, 2024),
            day=self._random.randint(1, 28),
        )
        return text[0].upper() + text[1:]

    def paragraph(self, sentences: int = 4) -> str:
        return " ".join(self.sentence() for _ in range(sentences))
