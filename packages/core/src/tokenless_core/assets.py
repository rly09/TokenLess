"""What `tokenless setup` can install, and whether it is there. Nothing here downloads."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from tokenless_core.retrieval.embeddings import MODELS
from tokenless_core.tokenizers.tiktoken_adapter import VOCABULARIES

DEFAULT_TOKENIZER = "o200k_base"
DEFAULT_MODEL = "bge-small-en-v1.5"
_BLOCK = 1024 * 1024


class AssetState(StrEnum):
    INSTALLED = "installed"
    MISSING = "missing"
    DAMAGED = "damaged"


@dataclass(frozen=True, slots=True)
class AssetFile:
    name: str
    url: str
    sha256: str
    size_bytes: int
    path: Path

    def state(self) -> AssetState:
        if not self.path.is_file():
            return AssetState.MISSING
        digest = hashlib.sha256()
        try:
            with self.path.open("rb") as handle:
                while block := handle.read(_BLOCK):
                    digest.update(block)
        except OSError:
            return AssetState.DAMAGED
        return AssetState.INSTALLED if digest.hexdigest() == self.sha256 else AssetState.DAMAGED


@dataclass(frozen=True, slots=True)
class Asset:
    name: str
    purpose: str
    source: str
    license: str
    files: tuple[AssetFile, ...]

    @property
    def size_bytes(self) -> int:
        return sum(file.size_bytes for file in self.files)

    def state(self) -> AssetState:
        states = {file.state() for file in self.files}
        if states == {AssetState.INSTALLED}:
            return AssetState.INSTALLED
        return AssetState.MISSING if states == {AssetState.MISSING} else AssetState.DAMAGED


def tokenizer_asset(name: str, folder: Path) -> Asset:
    """`folder` is the one given to `TiktokenCounter`."""
    vocabulary = VOCABULARIES[name]
    file = AssetFile(
        name=f"{name}.tiktoken",
        url=vocabulary.url,
        sha256=vocabulary.sha256,
        size_bytes=vocabulary.size_bytes,
        path=folder / vocabulary.cache_name,
    )
    return Asset(
        name=name,
        purpose="exact token counts for OpenAI models",
        source="OpenAI, the public vocabulary of its tiktoken library",
        license="tiktoken is MIT; no license is stated for the file itself",
        files=(file,),
    )


def model_asset(name: str, folder: Path) -> Asset:
    """`folder` is the one given to `load_embedding_model`."""
    spec = MODELS[name]
    base = f"https://huggingface.co/{spec.repository}/resolve/{spec.revision}"
    return Asset(
        name=name,
        purpose="search by meaning; runs on this computer",
        source=f"Hugging Face, {spec.repository} at revision {spec.revision[:12]}",
        license=spec.license,
        files=tuple(
            AssetFile(file, f"{base}/{file}", digest, spec.sizes[file], folder / name / file)
            for file, digest in spec.files.items()
        ),
    )
