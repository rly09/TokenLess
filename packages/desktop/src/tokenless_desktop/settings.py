"""Where the application keeps its data, and its limits."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from tokenless_core import EngineConfig

DEFAULT_MODEL = "bge-small-en-v1.5"


def default_home() -> Path:
    """The folder that the command line and the MCP server use too, for models."""
    return Path(os.environ.get("TOKENLESS_HOME", Path.home() / ".tokenless"))


@dataclass(frozen=True, slots=True)
class AppSettings:
    """The library has its own index, so deleting here never affects the other programs."""

    home: Path
    engine: EngineConfig = field(default_factory=EngineConfig)
    embedding_model: str | None = DEFAULT_MODEL  # None: keyword search only
    parsers: int = 2  # each may use `Limits.max_memory_bytes`
    context_tokens: int = 3000  # evidence for one question, estimated tokens

    @property
    def data_dir(self) -> Path:
        return self.home / "desktop"

    @property
    def documents_dir(self) -> Path:
        return self.data_dir / "documents"

    @property
    def incoming_dir(self) -> Path:
        return self.data_dir / "incoming"

    @property
    def library_path(self) -> Path:
        return self.data_dir / "library.sqlite3"

    @property
    def index_path(self) -> Path:
        return self.data_dir / "index.sqlite3"

    @property
    def models_dir(self) -> Path:
        return self.home / "models"
