"""Validated, immutable engine configuration."""

from __future__ import annotations

import hashlib
import json
import os
import tomllib
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from tokenless_core.errors import ErrorCode, TokenlessError

_MAX_SECONDS = 24 * 60 * 60
_MIN_MEMORY = 128 * 1024 * 1024  # macOS hangs while loading a system font with less than 96
_MAX_MEMORY = 1024**4


@dataclass(frozen=True, slots=True)
class Limits:
    max_file_bytes: int = 100 * 1024 * 1024
    max_pages: int = 2000
    # Wall-clock time of one document, including the start of its worker process.
    max_seconds: float = 300.0
    # Memory that the worker process may use for one document.
    max_memory_bytes: int = 1024 * 1024 * 1024
    max_text_chars: int = 10_000_000

    def __post_init__(self) -> None:
        _require(self.max_file_bytes > 0, "limits.max_file_bytes must be positive")
        _require(self.max_pages > 0, "limits.max_pages must be positive")
        _require(0 < self.max_seconds <= _MAX_SECONDS, "limits.max_seconds must be in (0, 86400]")
        _require(
            _MIN_MEMORY <= self.max_memory_bytes <= _MAX_MEMORY,
            "limits.max_memory_bytes must be between 128 MiB and 1 TiB",
        )
        _require(self.max_text_chars > 0, "limits.max_text_chars must be positive")


@dataclass(frozen=True, slots=True)
class FurnitureOptions:
    """Evidence required before a line is treated as a running header or footer."""

    enabled: bool = True
    margin_fraction: float = 0.12
    min_pages: int = 3
    min_page_fraction: float = 0.6
    y_tolerance: float = 3.0
    # Required blank space between the candidate and body text, in font sizes.
    min_gap: float = 0.8

    def __post_init__(self) -> None:
        _require(0 < self.margin_fraction <= 0.25, "furniture.margin_fraction must be in (0, 0.25]")
        _require(self.min_pages >= 2, "furniture.min_pages must be at least 2")
        _require(0.5 <= self.min_page_fraction <= 1, "furniture.min_page_fraction not in [0.5, 1]")
        _require(self.y_tolerance >= 0, "furniture.y_tolerance must not be negative")
        _require(self.min_gap >= 0, "furniture.min_gap must not be negative")


@dataclass(frozen=True, slots=True)
class ChunkingOptions:
    """Sizes in characters, so that one index serves every tokenizer."""

    target_chars: int = 1200
    max_chars: int = 2400
    min_chars: int = 250  # a shorter section is joined with the next one
    overlap_chars: int = 200  # whole sentences repeated when a section is divided

    def __post_init__(self) -> None:
        _require(self.min_chars >= 0, "chunking.min_chars must not be negative")
        _require(self.target_chars >= 100, "chunking.target_chars must be at least 100")
        _require(self.min_chars <= self.target_chars, "chunking.min_chars exceeds target_chars")
        _require(self.target_chars <= self.max_chars, "chunking.target_chars exceeds max_chars")
        _require(
            0 <= self.overlap_chars <= self.target_chars // 2,
            "chunking.overlap_chars must be between 0 and half of target_chars",
        )


@dataclass(frozen=True, slots=True)
class RetrievalOptions:
    top_k: int = 20
    bm25_k1: float = 1.2
    bm25_b: float = 0.75
    rrf_k: int = 60
    lexical_weight: float = 1.0
    semantic_weight: float = 1.0

    def __post_init__(self) -> None:
        _require(self.top_k > 0, "retrieval.top_k must be positive")
        _require(self.bm25_k1 >= 0, "retrieval.bm25_k1 must not be negative")
        _require(0 <= self.bm25_b <= 1, "retrieval.bm25_b must be in [0, 1]")
        _require(self.rrf_k > 0, "retrieval.rrf_k must be positive")
        _require(
            self.lexical_weight >= 0
            and self.semantic_weight >= 0
            and self.lexical_weight + self.semantic_weight > 0,
            "retrieval weights must not be negative, and one must be positive",
        )


@dataclass(frozen=True, slots=True)
class SelectionOptions:
    # A hit is used if its relevance, compared with the best hit, is at least this.
    min_relevance: float = 0.2
    max_chunks: int = 12
    # Chunks before and after each of the best `expand_hits` hits, within their section.
    neighbors: int = 1
    expand_hits: int = 1
    # Share of the question's terms, weighted by rarity, that the context must contain.
    min_confidence: float = 0.5

    def __post_init__(self) -> None:
        _require(0 <= self.min_relevance <= 1, "selection.min_relevance must be in [0, 1]")
        _require(self.max_chunks > 0, "selection.max_chunks must be positive")
        _require(self.neighbors >= 0, "selection.neighbors must not be negative")
        _require(self.expand_hits >= 0, "selection.expand_hits must not be negative")
        _require(0 <= self.min_confidence <= 1, "selection.min_confidence must be in [0, 1]")


@dataclass(frozen=True, slots=True)
class EngineConfig:
    limits: Limits = field(default_factory=Limits)
    furniture: FurnitureOptions = field(default_factory=FurnitureOptions)
    chunking: ChunkingOptions = field(default_factory=ChunkingOptions)
    retrieval: RetrievalOptions = field(default_factory=RetrievalOptions)
    selection: SelectionOptions = field(default_factory=SelectionOptions)

    def fingerprint(self) -> str:
        """Stable identifier for cache keys and benchmark records."""
        return _digest(asdict(self))

    def index_fingerprint(self) -> str:
        """Only the settings that change what an index contains."""
        settings = asdict(self)
        return _digest({name: settings[name] for name in ("limits", "furniture", "chunking")})


def _digest(settings: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()[:16]


def default_data_dir() -> Path:
    """The folder that the command line, the MCP server and the desktop application share."""
    return Path(os.environ.get("TOKENLESS_HOME", Path.home() / ".tokenless")).expanduser()


def load_config(path: Path) -> EngineConfig:
    """Load TOML. Unknown keys and wrong types are errors, not silently ignored."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise _invalid("Configuration file could not be read as TOML") from error
    sections: dict[str, Any] = {
        "limits": Limits,
        "furniture": FurnitureOptions,
        "chunking": ChunkingOptions,
        "retrieval": RetrievalOptions,
        "selection": SelectionOptions,
    }
    _require(raw.keys() <= sections.keys(), "Configuration contains an unknown section")
    built = {name: _build(sections[name], name, values) for name, values in raw.items()}
    return EngineConfig(**built)


def _build(cls: Any, section: str, values: object) -> Any:  # noqa: ANN401 - generic over sections
    if not isinstance(values, dict):
        raise _invalid(f"[{section}] must be a table")
    defaults = cls()
    known = {item.name for item in fields(cls)}
    for key, value in values.items():
        _require(key in known, f"Unknown setting in [{section}]")
        expected = type(getattr(defaults, key))
        accepted = (int, float) if expected is float else (expected,)
        is_bool_mismatch = isinstance(value, bool) and expected is not bool
        _require(
            isinstance(value, accepted) and not is_bool_mismatch,
            f"{section}.{key} must be of type {expected.__name__}",
        )
    return cls(**values)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise _invalid(message)


def _invalid(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.INVALID_CONFIG, message, stage="configuration")
