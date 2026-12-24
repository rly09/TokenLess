"""The place where a local language model can be connected. TokenLess ships none (ADR-024)."""

from __future__ import annotations

from typing import Protocol


class AnswerProvider(Protocol):
    """Writes an answer from a finished prompt.

    An implementation must run on this computer and must not need an account or a key. Anything
    else would send document text away, which needs an explicit decision of the user first.
    """

    @property
    def model_id(self) -> str:
        """Shown with every answer that this model wrote."""

    def generate(self, prompt: str) -> str:
        """May take long and may raise any exception. Citations are written as [1]."""
