"""Run a small BERT sentence encoder on the CPU with numpy.

A general runtime such as ONNX Runtime would be faster, but has no build for every Python version
that TokenLess supports. The weights are read from safetensors, a format that cannot contain code.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from typing import Any

import numpy as np

from tokenless_core.retrieval.embeddings.base import Vector
from tokenless_core.retrieval.embeddings.wordpiece import WordPiece

_WINDOW = 254  # tokens per vector, without [CLS] and [SEP]
_STRIDE = 200
_BATCH_TOKENS = 8192

_Array = Any  # numpy arrays; their generic parameters would hide the code


class BertEmbedder:
    def __init__(
        self,
        weights: bytes,
        config: bytes,
        vocabulary: bytes,
        *,
        model_id: str,
        pooling: str,
        query_prefix: str = "",
    ) -> None:
        settings = json.loads(config)
        self._heads = int(settings["num_attention_heads"])
        self._layers = int(settings["num_hidden_layers"])
        self._epsilon = float(settings["layer_norm_eps"])
        self._weights = _read_safetensors(weights)
        self._tokens = WordPiece(vocabulary.decode("utf-8"))
        self._pooling = pooling
        self._query_prefix = query_prefix
        self._dimensions = int(settings["hidden_size"])
        self._id = f"{model_id}/w{_WINDOW}-{_STRIDE}"

    @property
    def model_id(self) -> str:
        return self._id

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def embed_passages(self, texts: Sequence[str]) -> list[list[Vector]]:
        windows: list[tuple[int, list[int]]] = []
        for index, text in enumerate(texts):
            ids = self._tokens.encode(text)
            last = max(0, len(ids) - _WINDOW + _STRIDE - 1) // _STRIDE
            windows.extend(
                (index, ids[n * _STRIDE : n * _STRIDE + _WINDOW]) for n in range(last + 1)
            )
        result: list[list[Vector]] = [[] for _ in texts]
        # Similar lengths together, so that little padding is computed.
        order = sorted(range(len(windows)), key=lambda i: len(windows[i][1]))
        vectors: dict[int, Vector] = {}
        while order:
            longest = len(windows[order[-1]][1]) + 2
            count = max(1, _BATCH_TOKENS // longest)
            batch, order = order[-count:], order[:-count]
            encoded = self._encode([windows[i][1] for i in batch])
            vectors.update(zip(batch, encoded.tolist(), strict=True))
        for number, (index, _) in enumerate(windows):
            result[index].append(vectors[number])
        return result

    def embed_query(self, text: str) -> Vector:
        ids = self._tokens.encode(self._query_prefix + text)[:510]
        vector: Vector = self._encode([ids])[0].tolist()
        return vector

    def _encode(self, sequences: Sequence[Sequence[int]]) -> _Array:
        length = max(len(ids) for ids in sequences) + 2
        tokens = np.full((len(sequences), length), self._tokens.pad)
        mask = np.zeros((len(sequences), length), dtype=np.float32)
        for row, ids in enumerate(sequences):
            tokens[row, : len(ids) + 2] = [self._tokens.cls, *ids, self._tokens.sep]
            mask[row, : len(ids) + 2] = 1
        hidden = self._forward(tokens, mask)
        if self._pooling == "cls":
            pooled = hidden[:, 0]
        else:
            pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        return pooled / np.linalg.norm(pooled, axis=1, keepdims=True)

    def _forward(self, tokens: _Array, mask: _Array) -> _Array:
        weights = self._weights
        rows, length = tokens.shape
        size = self._dimensions // self._heads
        hidden = (
            weights["embeddings.word_embeddings.weight"][tokens]
            + weights["embeddings.position_embeddings.weight"][:length]
            + weights["embeddings.token_type_embeddings.weight"][0]
        )
        hidden = self._normalize(hidden, "embeddings.LayerNorm")
        hide_padding = (1 - mask[:, None, None, :]) * np.float32(-1e9)

        def split(values: _Array) -> _Array:
            return values.reshape(rows, length, self._heads, size).transpose(0, 2, 1, 3)

        for layer in range(self._layers):
            name = f"encoder.layer.{layer}"
            query, key, value = (
                split(self._linear(hidden, f"{name}.attention.self.{part}"))
                for part in ("query", "key", "value")
            )
            scores = query @ key.transpose(0, 1, 3, 2) / np.float32(math.sqrt(size)) + hide_padding
            scores = np.exp(scores - scores.max(axis=-1, keepdims=True))
            scores /= scores.sum(axis=-1, keepdims=True)
            mixed = (scores @ value).transpose(0, 2, 1, 3).reshape(rows, length, -1)
            mixed = self._linear(mixed, f"{name}.attention.output.dense")
            hidden = self._normalize(hidden + mixed, f"{name}.attention.output.LayerNorm")
            wide = _gelu(self._linear(hidden, f"{name}.intermediate.dense"))
            hidden = self._normalize(
                hidden + self._linear(wide, f"{name}.output.dense"), f"{name}.output.LayerNorm"
            )
        return hidden

    def _linear(self, values: _Array, name: str) -> _Array:
        return values @ self._weights[f"{name}.weight"].T + self._weights[f"{name}.bias"]

    def _normalize(self, values: _Array, name: str) -> _Array:
        centered = values - values.mean(axis=-1, keepdims=True)
        variance = (centered * centered).mean(axis=-1, keepdims=True)
        scaled = centered / np.sqrt(variance + np.float32(self._epsilon))
        return scaled * self._weights[f"{name}.weight"] + self._weights[f"{name}.bias"]


# erf(x) for x >= 0 on a fine grid. numpy has no erf, and BERT was trained with the exact GELU.
_GRID_STEP = 1 / 512
_ERF = np.array([math.erf(i * _GRID_STEP) for i in range(4 * 512 + 2)], dtype=np.float32)


def _gelu(values: _Array) -> _Array:
    """x * P(X <= x) for a normal distribution, by linear interpolation of erf."""
    scaled = np.minimum(np.abs(values) * np.float32(math.sqrt(0.5) / _GRID_STEP), 4 * 512)
    index = scaled.astype(np.int32)
    below = _ERF[index]
    erf = below + (_ERF[index + 1] - below) * (scaled - index)
    return values * np.float32(0.5) * (1 + np.copysign(erf, values))


def _read_safetensors(data: bytes) -> dict[str, _Array]:
    """8 bytes of header length, a JSON header, then the raw tensors."""
    header_size = int.from_bytes(data[:8], "little")
    header = json.loads(data[8 : 8 + header_size])
    body = memoryview(data)[8 + header_size :]
    tensors = {}
    for name, entry in header.items():
        if name == "__metadata__" or entry["dtype"] != "F32":
            continue
        start, end = entry["data_offsets"]
        values = np.frombuffer(body[start:end], dtype="<f4").reshape(entry["shape"])
        tensors[name.removeprefix("bert.")] = values
    return tensors
