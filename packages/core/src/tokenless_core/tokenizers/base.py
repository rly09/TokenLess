from __future__ import annotations

from typing import Protocol

EXACT = "local_tokenizer_text_only"
ESTIMATED = "estimated"


class TokenCounter(Protocol):
    @property
    def tokenizer_id(self) -> str:
        """Name and version, recorded with every count."""

    @property
    def count_type(self) -> str:
        """`EXACT` for the model's own tokenizer, `ESTIMATED` for anything else."""

    def count(self, text: str) -> int: ...
