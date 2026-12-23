from __future__ import annotations

from typing import Protocol

from tokenless_core.config import Limits
from tokenless_core.intake import SourceFile
from tokenless_core.models import Document


class Parser(Protocol):
    """Replaceable extraction backend. Must not modify the source or use the network."""

    @property
    def parser_id(self) -> str: ...

    def parse(self, source: SourceFile, limits: Limits) -> Document: ...
