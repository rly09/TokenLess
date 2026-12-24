"""Paired comparison of two arms, with the uncertainty that this small sample has."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from retrieval.metrics import interval

_Z = 1.959964
_Z_POWER = 0.841621  # 80 %
_MIN_DOCUMENTS = 30  # below this, a bootstrap over documents gives too narrow intervals


def exact_bound(events: int, n: int, *, upper: bool, level: float = 0.975) -> float:
    """One-sided Clopper-Pearson bound of a proportion."""
    if events == (n if upper else 0):
        return float(upper)

    def tail(p: float) -> float:
        """P(at most `events`) for the upper bound, P(at least `events`) for the lower one."""
        counts = range(events + 1) if upper else range(events, n + 1)
        return sum(math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in counts)

    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        above = tail(middle) > 1 - level
        low, high = (middle, high) if above == upper else (low, middle)
    return (low + high) / 2


@dataclass(frozen=True)
class Comparison:
    questions: int
    documents: int
    difference: float
    low: float  # 95 % bootstrap over documents
    high: float
    better: int
    worse: int
    cautious_low: float  # from the exact bounds of `better` and `worse`
    questions_needed: int | None  # for 80 % power at the margin, if the arms are equal
    conclusion: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compare(differences: Mapping[str, Sequence[float]], margin: float) -> Comparison:
    """`differences`: one value for each question (method minus baseline), by document."""
    values = [value for group in differences.values() for value in group]
    n, documents = len(values), sum(1 for group in differences.values() if group)
    if not n:
        raise ValueError("nothing to compare")
    mean = sum(values) / n
    low, high = interval({name: group for name, group in differences.items() if group})
    better, worse = sum(v > 0 for v in values), sum(v < 0 for v in values)
    # The bootstrap knows only what is in the sample: without a single difference its interval has
    # no width. The exact bounds do not have this error, but ignore that documents differ.
    cautious = exact_bound(better, n, upper=False) - exact_bound(worse, n, upper=True)
    return Comparison(
        questions=n,
        documents=documents,
        difference=mean,
        low=low,
        high=high,
        better=better,
        worse=worse,
        cautious_low=cautious,
        questions_needed=questions_needed(differences, margin),
        conclusion=_conclusion(low, high, cautious, margin),
    )


def questions_needed(differences: Mapping[str, Sequence[float]], margin: float) -> int | None:
    """With the variance and the similarity within documents that this sample shows."""
    groups = [group for group in differences.values() if group]
    values = [value for group in groups for value in group]
    if len(values) < 2 or len(groups) < 2:
        return None
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    if not variance:
        return None
    # Variance of the mean with whole documents as units, compared with single questions.
    clustered = sum((sum(group) - mean * len(group)) ** 2 for group in groups)
    clustered *= len(groups) / (len(groups) - 1) / len(values) ** 2
    effect = max(1.0, clustered / (variance / len(values)))
    return math.ceil((_Z + _Z_POWER) ** 2 * variance * effect / margin**2)


def _conclusion(low: float, high: float, cautious: float, margin: float) -> str:
    if high < 0:
        return "worse in this sample"
    if low > -margin and cautious > -margin:
        return "loss within the provisional margin in this sample; not proof of equal quality"
    return "inconclusive: a loss larger than the margin is not excluded"


def sample_note(comparison: Comparison, margin: float) -> str:
    notes = []
    needed = comparison.questions_needed
    if needed is None:
        notes.append("no difference was seen, so the needed sample size cannot be estimated")
    elif needed > comparison.questions:
        notes.append(
            f"about {needed} questions are needed for {100 * margin:.0f} points at 80 % power, "
            f"and there are {comparison.questions}"
        )
    if comparison.documents < _MIN_DOCUMENTS:
        notes.append(f"{comparison.documents} documents are few for an interval over documents")
    return "; ".join(notes) or "sufficient for the margin"


def average(values: Sequence[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def percentile(values: Sequence[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def with_interval(
    values: Mapping[str, Sequence[float]],
    statistic: Callable[[Mapping[str, Sequence[float]]], tuple[float, float]] = interval,
) -> tuple[float, float, float] | None:
    known = {name: group for name, group in values.items() if group}
    flat = [value for group in known.values() for value in group]
    if not flat:
        return None
    return (sum(flat) / len(flat), *statistic(known))
