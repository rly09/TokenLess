"""Reviewed local models, with fixed revisions and checksums.

The files are fetched explicitly with `tokenless setup`. Nothing here downloads.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from tokenless_core.errors import ErrorCode, TokenlessError

if TYPE_CHECKING:
    from tokenless_core.retrieval.embeddings.base import EmbeddingProvider

_VOCABULARY = "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3"


@dataclass(frozen=True, slots=True)
class ModelSpec:
    name: str
    repository: str
    revision: str
    license: str
    files: Mapping[str, str]  # name -> SHA-256
    pooling: str  # "cls" or "mean"
    query_prefix: str = ""
    sizes: Mapping[str, int] = field(default_factory=dict)  # name -> bytes


MODELS = {
    spec.name: spec
    for spec in (
        ModelSpec(
            name="bge-small-en-v1.5",
            repository="BAAI/bge-small-en-v1.5",
            revision="5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
            license="MIT",
            files={
                "config.json": "094f8e891b932f2000c92cfc663bac4c62069f5d8af5b5278c4306aef3084750",
                "vocab.txt": _VOCABULARY,
                "model.safetensors": (
                    "3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad"
                ),
            },
            pooling="cls",
            query_prefix="Represent this sentence for searching relevant passages: ",
            sizes={"config.json": 743, "vocab.txt": 231_508, "model.safetensors": 133_466_304},
        ),
        ModelSpec(
            name="all-MiniLM-L6-v2",
            repository="sentence-transformers/all-MiniLM-L6-v2",
            revision="1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
            license="Apache-2.0",
            files={
                "config.json": "953f9c0d463486b10a6871cc2fd59f223b2c70184f49815e7efbcab5d8908b41",
                "vocab.txt": _VOCABULARY,
                "model.safetensors": (
                    "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"
                ),
            },
            pooling="mean",
            sizes={"config.json": 612, "vocab.txt": 231_508, "model.safetensors": 90_868_376},
        ),
    )
}


def load_embedding_model(name: str, models_dir: Path) -> EmbeddingProvider:
    """Verify the files of a reviewed model and load it."""
    spec = MODELS.get(name)
    if spec is None:
        raise unavailable("This embedding model is not in the list of reviewed models.")
    install = f"tokenless setup --tokenizer none --embedding-model {spec.name}"
    files = {}
    for file_name, expected in spec.files.items():
        path = models_dir / spec.name / file_name
        if not path.is_file():
            raise unavailable(f"Model not installed. Install it with: {install}")
        files[file_name] = path.read_bytes()
        if hashlib.sha256(files[file_name]).hexdigest() != expected:
            raise unavailable(f"Model checksum mismatch. Install it again with: {install}")
    try:
        from tokenless_core.retrieval.embeddings.bert import BertEmbedder
    except ImportError as error:
        raise unavailable("numpy is needed: install tokenless-core[semantic].") from error
    return BertEmbedder(
        files["model.safetensors"],
        files["config.json"],
        files["vocab.txt"],
        model_id=f"{spec.name}@{spec.revision[:12]}",
        pooling=spec.pooling,
        query_prefix=spec.query_prefix,
    )


def unavailable(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.EMBEDDING_UNAVAILABLE, message, stage="embedding")
