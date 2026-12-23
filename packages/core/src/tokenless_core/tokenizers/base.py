from __future__ import annotations

from typing import Protocol


class TokenCounter(Protocol):
    @property
    def tokenizer_id(self) -> str:
        """Name and version, recorded with every count."""

    def count(self, text: str) -> int: ...
