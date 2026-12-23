"""Validated, immutable engine configuration."""

from __future__ import annotations

import hashlib
import json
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
class EngineConfig:
    limits: Limits = field(default_factory=Limits)
    furniture: FurnitureOptions = field(default_factory=FurnitureOptions)

    def fingerprint(self) -> str:
        """Stable identifier for cache keys and benchmark records."""
        payload = json.dumps(asdict(self), sort_keys=True).encode()
        return hashlib.sha256(payload).hexdigest()[:16]


def load_config(path: Path) -> EngineConfig:
    """Load TOML. Unknown keys and wrong types are errors, not silently ignored."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise _invalid("Configuration file could not be read as TOML") from error
    sections: dict[str, Any] = {"limits": Limits, "furniture": FurnitureOptions}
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
