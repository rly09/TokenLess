"""Long runs of `y`, and the same stems as the recursive functions that the stemmer had before."""

from __future__ import annotations

import re
import time
from itertools import pairwise
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from helpers import GOLDEN
from tokenless_core.retrieval import stemmer
from tokenless_core.retrieval.analysis import normalize, query_terms, terms
from tokenless_core.retrieval.stemmer import stem

SUFFIXES = sorted(
    {*stemmer._STEP2, *stemmer._STEP3, *stemmer._STEP4}
    | {"", "sses", "ies", "s", "ss", "eed", "ed", "ing", "y", "e", "ll", "ated", "bling", "izing"}
)


def _is_consonant(word: str, index: int) -> bool:
    if word[index] in "aeiou":
        return False
    return word[index] != "y" or index == 0 or not _is_consonant(word, index - 1)


def _measure(word: str) -> int:
    kinds = [_is_consonant(word, index) for index in range(len(word))]
    return sum(not before and after for before, after in pairwise(kinds))


def _has_vowel(word: str) -> bool:
    return any(not _is_consonant(word, index) for index in range(len(word)))


def _double_consonant(word: str) -> bool:
    return len(word) > 1 and word[-1] == word[-2] and _is_consonant(word, len(word) - 1)


def _short_end(word: str) -> bool:
    size = len(word)
    return (
        size > 2
        and _is_consonant(word, size - 3)
        and not _is_consonant(word, size - 2)
        and _is_consonant(word, size - 1)
        and word[-1] not in "wxy"
    )


def old_stem(word: str) -> str:
    """The stem with the earlier functions, without the cache that `stem` shares."""
    with patch.multiple(
        stemmer,
        _measure=_measure,
        _has_vowel=_has_vowel,
        _double_consonant=_double_consonant,
        _short_end=_short_end,
    ):
        return stem.__wrapped__(word)


@pytest.mark.parametrize("suffix", ["", "ational", "ed", "eed", "ing", "e", "ll", "s"])
def test_long_runs_of_y_neither_fail_nor_block(suffix: str) -> None:
    start = time.process_time()
    found = stem.__wrapped__("y" * 50_000 + suffix)
    # About 0.02 s. Time that grows with the square of the length would be more than 60 s.
    assert time.process_time() - start < 5
    # The kind of a `y` in a run depends only on whether its place is odd or even.
    assert len(found) - 50_000 == len(old_stem("y" * 200 + suffix)) - 200


def test_a_long_run_of_y_in_a_document_or_a_question() -> None:
    word = "y" * 2000 + "ational"
    assert terms(word) == query_terms(word) == ["y" * 2000]


def test_fixture_words_keep_their_stems() -> None:
    text = "\n".join(path.read_text(encoding="utf-8") for path in sorted(GOLDEN.glob("*.md")))
    words = set(re.findall(r"[^\W_]+", normalize(text)))
    assert len(words) > 500
    assert {word: stem(word) for word in words} == {word: old_stem(word) for word in words}


@settings(max_examples=1000)
@given(
    st.one_of(st.text("aeioubstlzwxy", max_size=12), st.text("ay", max_size=60)),
    st.sampled_from(SUFFIXES),
    st.sampled_from(SUFFIXES),
)
def test_generated_words_keep_their_stems(start: str, middle: str, end: str) -> None:
    word = start + middle + end
    assert stem(word) == old_stem(word)
