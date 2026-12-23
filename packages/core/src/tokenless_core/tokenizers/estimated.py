"""An explicit approximation for models whose tokenizer is not available locally (ADR-011).

It is never chosen automatically. Tables of numbers and languages other than English can need more
tokens than it says, so the budget keeps a safety margin for it.
"""

from __future__ import annotations

import math

from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.tokenizers.base import ESTIMATED


class EstimatedCounter:
    count_type = ESTIMATED

    def __init__(self, chars_per_token: float = 3.0) -> None:
        if chars_per_token <= 0:
            raise TokenlessError(
                ErrorCode.INVALID_CONFIG, "chars_per_token must be positive", stage="tokenization"
            )
        self._chars_per_token = chars_per_token

    @property
    def tokenizer_id(self) -> str:
        return f"estimate/{self._chars_per_token:g}-chars-per-token"

    def count(self, text: str) -> int:
        return math.ceil(len(text) / self._chars_per_token)
