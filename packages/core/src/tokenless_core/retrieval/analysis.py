"""Turn text into search terms. Documents and questions go through the same steps."""

from __future__ import annotations

import re
import unicodedata

from tokenless_core.retrieval.stemmer import stem

ANALYSIS_VERSION = "2"

_SUBSCRIPT = re.compile(r"_(?:\{([^{}]*)\}|(?=\w))")
# Starts only where a run of letters and digits starts. Otherwise a long run without `_` is tried
# again from each of its characters, which takes quadratic time.
_IDENTIFIER = re.compile(r"(?<![^\W_])[^\W_]+(?:_+[^\W_]+)+")
_WORD = re.compile(r"[^\W_]+(?:[-'./,&][^\W_]+)*")
_PART = re.compile(r"[^\W_]+")
_NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+")
_DASHES = str.maketrans({"‐": "-", "‑": "-", "–": "-", "’": "'", "‘": "'", "\u00ad": None})

# Function words and words that only mark a question.
STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "to",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "whom",
        "whose",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "about",
        "also",
        "according",
        "tell",
        "explain",
        "describe",
    ]
)


def normalize(text: str) -> str:
    """Compatible characters, lower case, plain dashes; subscripts joined, superscripts apart."""
    text = _SUBSCRIPT.sub(lambda match: match[1] or "", text)
    text = unicodedata.normalize("NFKC", text.translate(_DASHES)).casefold()
    return text.replace("^", " ")


def terms(text: str) -> list[str]:
    """Stems, plus the whole of each compound, such as `input-output` or `604-32-031`.

    `max_tokens` gives `maxtoken`, which also finds a real subscript, and its parts.
    """
    found: list[str] = []
    for match in _WORD.finditer(normalize(text)):
        word = match[0]
        if _NUMBER.fullmatch(word):
            found.append(word.replace(",", ""))
            continue
        word = word.removesuffix("'s")
        parts = _PART.findall(word)
        if len(parts) > 1:
            found.append(word)
        found.extend(stem(part) for part in parts)
    found.extend(stem(part) for part in _identifier_parts(text))
    return found


def query_terms(text: str) -> list[str]:
    """Distinct terms without function words, unless nothing else is left."""
    words = _WORD.findall(normalize(text))
    kept = [word for word in words if word not in STOPWORDS]
    found = [term for word in kept or words for term in terms(word)]
    found.extend(stem(part) for part in _identifier_parts(text) if part not in STOPWORDS)
    return list(dict.fromkeys(found))


def _identifier_parts(text: str) -> list[str]:
    """`max` and `tokens` of `max_tokens`. Single characters and digits are left out: they are
    mostly the letters and indices of formulas, such as `x_1`."""
    plain = unicodedata.normalize("NFKC", text.translate(_DASHES)).casefold()
    return [
        part
        for match in _IDENTIFIER.finditer(plain)
        for part in _PART.findall(match[0])
        if len(part) > 1 and not part.isdecimal()
    ]


def phrase_key(text: str) -> str:
    """Words in order without stemming, for exact matches across line breaks and punctuation."""
    return f" {' '.join(_PART.findall(normalize(text)))} "
