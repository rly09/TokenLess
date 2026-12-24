from __future__ import annotations

import math
from dataclasses import dataclass

from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.tokenizers import ESTIMATED

_ESTIMATE_MARGIN = 0.15


@dataclass(frozen=True, slots=True)
class TokenBudget:
    """Tokens that the whole prompt may use: instructions, question, page marks and text."""

    max_prompt_tokens: int
    # Tokens that a host adds around a message, such as role marks. They differ by provider and
    # are not part of the text that is counted here.
    overhead_tokens: int = 16
    # Share kept free. None: nothing for the model's own tokenizer, 15 % for an estimate.
    safety_margin: float | None = None

    def __post_init__(self) -> None:
        if self.max_prompt_tokens <= 0:
            raise _invalid("The token budget must be positive.")
        if self.overhead_tokens < 0:
            raise _invalid("The token overhead must not be negative.")
        if self.safety_margin is not None and not 0 <= self.safety_margin < 1:
            raise _invalid("The safety margin must be in [0, 1).")

    @classmethod
    def for_context_window(
        cls, window: int, *, reserved_output: int, other_input: int = 0
    ) -> TokenBudget:
        """What is left of a model's window after the answer, the chat history and tools."""
        return cls(window - reserved_output - other_input)

    def available(self, count_type: str) -> int:
        """Tokens for the prompt text itself."""
        return self.max_prompt_tokens - self.overhead_tokens - self._margin(count_type)

    def needed(self, prompt_tokens: int, count_type: str) -> int:
        """The smallest budget with these settings that holds a prompt of this size."""
        share = self._share(count_type)
        budget = math.ceil((prompt_tokens + self.overhead_tokens) / (1 - share))
        while budget - self.overhead_tokens - math.ceil(budget * share) < prompt_tokens:
            budget += 1
        return budget

    def _margin(self, count_type: str) -> int:
        return math.ceil(self.max_prompt_tokens * self._share(count_type))

    def _share(self, count_type: str) -> float:
        if self.safety_margin is not None:
            return self.safety_margin
        return _ESTIMATE_MARGIN if count_type == ESTIMATED else 0.0


def _invalid(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.INVALID_CONFIG, message, stage="selection")
