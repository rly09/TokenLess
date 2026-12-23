"""WordPiece tokenization as used by uncased BERT models."""

from __future__ import annotations

import unicodedata
from functools import lru_cache

_LONGEST_WORD = 100


class WordPiece:
    def __init__(self, vocabulary: str) -> None:
        self._ids = {token: index for index, token in enumerate(vocabulary.splitlines())}
        self.cls = self._ids["[CLS]"]
        self.sep = self._ids["[SEP]"]
        self.pad = self._ids["[PAD]"]
        self._unknown = self._ids["[UNK]"]
        self._word = lru_cache(maxsize=50_000)(self._pieces)

    def encode(self, text: str) -> list[int]:
        """Token IDs without the special tokens."""
        return [piece for word in _words(text) for piece in self._word(word)]

    def _pieces(self, word: str) -> tuple[int, ...]:
        if len(word) > _LONGEST_WORD:
            return (self._unknown,)
        pieces = []
        start = 0
        while start < len(word):
            for end in range(len(word), start, -1):
                piece = self._ids.get(("##" if start else "") + word[start:end])
                if piece is not None:
                    break
            else:
                return (self._unknown,)
            pieces.append(piece)
            start = end
        return tuple(pieces)


def _words(text: str) -> list[str]:
    spaced = []
    for char in unicodedata.normalize("NFD", text.lower()):
        category = unicodedata.category(char)
        if category == "Mn" or char == "\ufffd":
            continue
        if char.isspace():
            spaced.append(" ")
        elif category[0] == "C":
            continue
        elif _is_punctuation(char, category) or _is_cjk(char):
            spaced.append(f" {char} ")
        else:
            spaced.append(char)
    return "".join(spaced).split()


def _is_punctuation(char: str, category: str) -> bool:
    return category[0] == "P" or (char.isascii() and not char.isalnum())


def _is_cjk(char: str) -> bool:
    code = ord(char)
    return 0x3400 <= code <= 0x4DBF or 0x4E00 <= code <= 0x9FFF or 0xF900 <= code <= 0xFAFF
