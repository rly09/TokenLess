"""Validated settings of the server. The engine has its own configuration (`EngineConfig`)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from tokenless_core import EngineConfig, ErrorCode, TokenlessError
from tokenless_core.integration import MODELS

MIN_BUDGET = 300  # room for the status lines of a reply and a short passage


@dataclass(frozen=True, slots=True)
class ServerSettings:
    allowed: tuple[Path, ...]
    data_dir: Path
    engine: EngineConfig = field(default_factory=EngineConfig)
    default_budget: int = 2000
    max_budget: int = 20_000
    token_model: str | None = None  # None: estimated counts, with a safety margin
    embedding_model: str | None = "bge-small-en-v1.5"  # None: BM25 only
    # Passages that are embedded without being asked for, about 0.1 s each. A client waits for it.
    embed_limit: int = 200
    # Each parser may use `Limits.max_memory_bytes`.
    max_parsers: int = 2
    # Spaces of context packs that the client may use. Empty: there are no tools for packs.
    pack_spaces: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require(
            MIN_BUDGET <= self.default_budget <= self.max_budget,
            f"Budgets must satisfy {MIN_BUDGET} <= default <= maximum.",
        )
        _require(self.embed_limit >= 0, "The embedding limit must not be negative.")
        _require(1 <= self.max_parsers <= 32, "The number of parsers must be between 1 and 32.")
        _require(
            self.embedding_model is None or self.embedding_model in MODELS,
            f"The embedding model must be one of {', '.join(sorted(MODELS))}.",
        )


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise TokenlessError(ErrorCode.INVALID_CONFIG, message, stage="configuration")
