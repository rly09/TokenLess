"""Step 2, in the isolated environment: compare the NumPy encoder with PyTorch.

    cd research && ../.cache/venvs/evaluation/bin/python -m embedding_validation.compare

The reference is the model code of `transformers`, with the published `tokenizer.json` and pooling
settings that step 1 downloaded. It works offline. It imports no TokenLess code, so an error in
our encoder cannot hide in the reference.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Any

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import numpy as np

if TYPE_CHECKING:
    from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache"
EXPORT = CACHE / "embedding_validation"
RESULTS = Path(__file__).with_name("results.json")
_Array = Any  # numpy arrays and torch tensors, as in the encoder

# The text that the authors of each model put before a query.
MODELS = {
    "bge-small-en-v1.5": "Represent this sentence for searching relevant passages: ",
    "all-MiniLM-L6-v2": "",
}
REFERENCE_FILES = ("tokenizer.json", "1_Pooling/config.json")
# Fixed before the first comparison. A 32-bit encoder of this size should stay well inside them.
MAX_COMPONENT_ERROR = 1e-4
MIN_COSINE = 0.99999
MAX_SCORE_ERROR = 1e-4


def reference_folder(name: str) -> Path:
    return EXPORT / "reference" / name


def windows_of(ids: list[int], window: int, stride: int) -> list[list[int]]:
    """Every token is in a window, and a window starts every `stride` tokens."""
    starts = [0]
    while starts[-1] + window < len(ids):
        starts.append(starts[-1] + stride)
    return [ids[start : start + window] for start in starts]


class Reference:
    def __init__(self, name: str, *, double: bool) -> None:
        import torch
        from transformers import BertModel

        self._torch = torch
        self._type = torch.float64 if double else torch.float32
        self._model = BertModel.from_pretrained(
            CACHE / "models" / name, local_files_only=True, dtype=self._type
        ).eval()
        pooling = json.loads((reference_folder(name) / "1_Pooling" / "config.json").read_text())
        self._cls = bool(pooling["pooling_mode_cls_token"])
        if self._cls == bool(pooling["pooling_mode_mean_tokens"]):
            raise SystemExit(f"{name}: unexpected pooling settings")

    def encode(self, sequences: list[list[int]], cls: int, sep: int, batch: int = 32) -> _Array:
        torch = self._torch
        order = sorted(range(len(sequences)), key=lambda i: len(sequences[i]))
        result: dict[int, Any] = {}
        with torch.inference_mode():
            for start in range(0, len(order), batch):
                chosen = order[start : start + batch]
                length = max(len(sequences[i]) for i in chosen) + 2
                tokens = torch.zeros((len(chosen), length), dtype=torch.long)
                mask = torch.zeros((len(chosen), length), dtype=torch.long)
                for row, i in enumerate(chosen):
                    ids = [cls, *sequences[i], sep]
                    tokens[row, : len(ids)] = torch.tensor(ids)
                    mask[row, : len(ids)] = 1
                hidden = self._model(input_ids=tokens, attention_mask=mask).last_hidden_state
                if self._cls:
                    pooled = hidden[:, 0]
                else:
                    weight = mask[:, :, None].to(self._type)
                    pooled = (hidden * weight).sum(1) / weight.sum(1)
                pooled = torch.nn.functional.normalize(pooled, dim=1)
                for row, i in enumerate(chosen):
                    result[i] = pooled[row].numpy()
        return np.array([result[i] for i in range(len(sequences))])


def difference(ours: _Array, reference: _Array) -> dict[str, float]:
    error = np.abs(ours.astype(np.float64) - reference.astype(np.float64))
    lengths = np.linalg.norm(ours, axis=1) * np.linalg.norm(reference, axis=1)
    cosine = (ours.astype(np.float64) * reference).sum(axis=1) / lengths
    return {
        "vectors": len(ours),
        "max_component_error": float(error.max()),
        "mean_component_error": float(error.mean()),
        "min_cosine": float(cosine.min()),
    }


def rankings(
    content: dict[str, Any], owners: _Array, vectors: _Array, queries: _Array
) -> list[_Array]:
    """Scores of all chunks for each question: the best window of a chunk counts."""
    documents = np.array(content["documents"])
    scores = []
    for (_, document, _), query in zip(content["questions"], queries, strict=True):
        best = np.full(len(documents), -np.inf)
        np.maximum.at(best, owners, vectors.astype(np.float64) @ query.astype(np.float64))
        scores.append(best[documents == document])
    return scores


def compare_tokens(
    name: str,
    content: dict[str, Any],
    ours: _Array,
    tokenizer: Tokenizer,
    encode: Callable[[list[list[int]]], _Array],
) -> dict[str, Any]:
    def ids(texts: list[str]) -> list[list[int]]:
        return [e.ids for e in tokenizer.encode_batch(texts, add_special_tokens=False)]

    expected, edge_expected = ids(content["texts"]), ids(content["edge_cases"])
    wrong = {i for i, found in enumerate(content["ids"]) if found != expected[i]}
    wrong_edges = [i for i, found in enumerate(content["edge_ids"]) if found != edge_expected[i]]

    windows = [windows_of(t, content["window"], content["stride"]) for t in expected]
    owners = [n for n, parts in enumerate(windows) for _ in parts]
    if owners != ours["owners"].tolist():
        raise SystemExit(f"{name}: the windows of the two encoders do not match")
    vectors = encode([part for parts in windows for part in parts])
    prefix = MODELS[name]
    queries = encode([t[:510] for t in ids([prefix + q[2] for q in content["questions"]])])
    edges = encode([t[:510] for t in ids([prefix + t for t in content["edge_cases"]])])

    same = [i for i, n in enumerate(owners) if n not in wrong]
    good_edges = [i for i in range(len(edges)) if i not in wrong_edges]
    our_scores = rankings(content, ours["owners"], ours["vectors"], ours["queries"])
    scores = rankings(content, np.array(owners), vectors, queries)
    pairs = list(zip(our_scores, scores, strict=True))
    tops = [[np.argsort(-values, kind="stable")[:20].tolist() for values in pair] for pair in pairs]
    result: dict[str, Any] = {
        "chunks_with_other_token_ids": len(wrong),
        "tokenizer_failures": [
            {
                "document": content["documents"][i],
                "tokens": len(content["ids"][i]),
                "reference_tokens": len(expected[i]),
            }
            for i in sorted(wrong)
        ],
        "edge_case_failures": [content["edge_cases"][i][:60] for i in wrong_edges],
        "passages": difference(ours["vectors"], vectors),
        "passages_with_equal_ids": difference(ours["vectors"][same], vectors[same]),
        "queries": difference(ours["queries"], queries),
        "edge_queries_with_equal_ids": difference(
            ours["edge_queries"][good_edges], edges[good_edges]
        ),
        "ranking": {
            "questions": len(scores),
            "max_score_error": max(float(np.abs(a - b).max()) for a, b in pairs),
            "same_first_chunk": sum(a[0] == b[0] for a, b in tops),
            "same_top_20_set": sum(set(a) == set(b) for a, b in tops),
            "same_top_20_order": sum(a == b for a, b in tops),
        },
    }
    result["within_tolerance"] = bool(
        all(
            result[part]["max_component_error"] <= MAX_COMPONENT_ERROR
            and result[part]["min_cosine"] >= MIN_COSINE
            for part in ("passages", "queries")
        )
        and result["ranking"]["max_score_error"] <= MAX_SCORE_ERROR
    )
    return result


def compare(name: str) -> dict[str, Any]:
    import torch
    from tokenizers import Tokenizer

    torch.set_num_threads(4)  # the two models run at the same time
    content = json.loads((EXPORT / f"{name}.json").read_text())
    ours = np.load(EXPORT / f"{name}.npz")
    tokenizer = Tokenizer.from_file(str(reference_folder(name) / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    cls, sep = tokenizer.token_to_id("[CLS]"), tokenizer.token_to_id("[SEP]")
    single = Reference(name, double=False)
    known: dict[tuple[int, ...], Any] = {}

    def encode(sequences: list[list[int]]) -> _Array:
        new = sorted({tuple(s) for s in sequences} - known.keys())
        if new:
            known.update(zip(new, single.encode([list(s) for s in new], cls, sep), strict=True))
        return np.array([known[tuple(s)] for s in sequences])

    published = compare_tokens(name, content, ours, tokenizer, encode)
    # `[CLS]` that is printed in a document becomes a control token in the published tokenizer.
    # Ours reads it as text, so that a document cannot write control tokens.
    tokenizer.encode_special_tokens = True
    as_text = compare_tokens(name, content, ours, tokenizer, encode)

    # 64-bit arithmetic on a sample shows how much of a difference is only rounding.
    parts = [w for t in content["ids"] for w in windows_of(t, content["window"], content["stride"])]
    sample = list(range(0, len(parts), max(1, len(parts) // 200)))
    chosen = [parts[i] for i in sample]
    exact = Reference(name, double=True).encode(chosen, cls, sep)
    return {
        "chunks": len(content["texts"]),
        "tokens": sum(len(t) for t in content["ids"]),
        "edge_cases": len(content["edge_cases"]),
        "published_tokenizer": published,
        "control_tokens_read_as_text": as_text,
        "against_64_bit": {
            "numpy_32_bit": difference(ours["vectors"][sample], exact),
            "pytorch_32_bit": difference(encode(chosen), exact),
        },
        "reference_files": {
            file: hashlib.sha256((reference_folder(name) / file).read_bytes()).hexdigest()
            for file in ("tokenizer.json", "1_Pooling/config.json")
        },
    }


def main() -> None:
    import tokenizers
    import torch
    import transformers

    with ProcessPoolExecutor(len(MODELS)) as pool:
        models = dict(zip(MODELS, pool.map(compare, MODELS), strict=True))
    results = {
        "environment": {
            "python": platform.python_version(),
            "machine": platform.machine(),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "tokenizers": tokenizers.__version__,
            "numpy": np.__version__,
        },
        "tolerances": {
            "max_component_error": MAX_COMPONENT_ERROR,
            "min_cosine": MIN_COSINE,
            "max_score_error": MAX_SCORE_ERROR,
        },
        "models": models,
    }
    RESULTS.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(results, indent=1, ensure_ascii=False))
    if not all(m["control_tokens_read_as_text"]["within_tolerance"] for m in models.values()):
        sys.exit("A value is outside the tolerance.")


if __name__ == "__main__":
    main()
