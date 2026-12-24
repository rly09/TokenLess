"""Step 1, in the project environment: write the output of the NumPy encoder to a local file.

    cd research && ../.venv/bin/python -m embedding_validation.export

The file holds document text, so it stays in `.cache`. Step 2 is `compare.py`.
"""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import requests

from retrieval.metrics import load_questions
from tokenless_core import ContextEngine, IndexStore
from tokenless_core.config import EngineConfig
from tokenless_core.retrieval.embeddings import MODELS, EmbeddingProvider, load_embedding_model
from tokenless_core.retrieval.embeddings.bert import _STRIDE, _WINDOW
from tokenless_core.retrieval.embeddings.models import ModelSpec
from tokenless_core.retrieval.embeddings.wordpiece import WordPiece

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache"
OUT = CACHE / "embedding_validation"
REFERENCE_FILES = ("tokenizer.json", "1_Pooling/config.json")
EDGE_CASES = (
    "",
    " ",
    "a",
    "Naïve café, RÉSUMÉ and Ångström",
    "e\u0301 against \u00e9",
    "x² + y₂ = 10⁻³ µg/L ± 5 %",
    "ﬁnancial oﬃce, ligatures",
    "soft\u00adhyphen, zero\u200bwidth, no\u00a0break",
    "control\x07character and \ufffd replacement",
    "漢字かな交じり文 and 한국어",
    "\U00020000 is a rare CJK character",
    "Straße İstanbul ΣΊΣΥΦΟΣ",
    "https://example.org/a_b?c=d&e=f#g",
    "$1,234.56 (12.5%) [p. 3] {x} <tag> `code` ~tilde~ ^caret|",
    "“Quotes” — dashes – and… ellipsis",
    "w" * 101,
    "w" * 100,
    "[CLS] and [MASK] written in a document",
    "emoji \U0001f600 and \u2603",
    "word " * 300,
    "number 0.0010 " * 60,
)


def _same(encoder: EmbeddingProvider) -> EmbeddingProvider:
    return encoder


def fetch_reference(spec: ModelSpec) -> None:
    """Public files at the pinned revision. No document data is sent."""
    for file in REFERENCE_FILES:
        target = OUT / "reference" / spec.name / file
        if target.is_file():
            continue
        url = f"https://huggingface.co/{spec.repository}/resolve/{spec.revision}/{file}"
        response = requests.get(url, headers={"User-Agent": "model-fetch/1.0"}, timeout=60)
        response.raise_for_status()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(response.content)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    questions = load_questions(ROOT / "research" / "retrieval" / "questions.jsonl")
    for name, spec in MODELS.items():
        fetch_reference(spec)
        encoder = load_embedding_model(name, CACHE / "models")
        vocabulary = (CACHE / "models" / name / "vocab.txt").read_text(encoding="utf-8")
        tokenizer = WordPiece(vocabulary)
        texts: list[str] = []
        documents: list[str] = []
        vectors: list[Any] = []
        owners: list[int] = []
        for document in sorted({q.document for q in questions}):
            store = CACHE / "benchmark" / f"{document}.sqlite3"
            engine = ContextEngine(
                IndexStore(store), EngineConfig(), embedder=partial(_same, encoder)
            )
            index = engine.index(next((CACHE / "corpus").rglob(f"{document}.pdf")))
            engine.rank(index, "warm up", "semantic")
            saved = IndexStore(store).load_vectors(index.key, encoder.model_id)
            if saved is None:
                raise SystemExit(f"{document}: no vectors")
            for chunk, windows in zip(index.chunks, saved, strict=True):
                owners.extend([len(texts)] * len(windows))
                texts.append(chunk.search_text)
                documents.append(document)
                vectors.extend(windows)
        content = {
            "window": _WINDOW,
            "stride": _STRIDE,
            "documents": documents,
            "texts": texts,
            "ids": [tokenizer.encode(text) for text in texts],
            "questions": [[q.id, q.document, q.text] for q in questions],
            "edge_cases": EDGE_CASES,
            "edge_ids": [tokenizer.encode(text) for text in EDGE_CASES],
        }
        (OUT / f"{name}.json").write_text(json.dumps(content))
        np.savez(
            OUT / f"{name}.npz",
            vectors=np.array(vectors, dtype=np.float32),
            owners=np.array(owners),
            queries=np.array([encoder.embed_query(q.text) for q in questions], dtype=np.float32),
            edge_queries=np.array([encoder.embed_query(t) for t in EDGE_CASES], dtype=np.float32),
        )
        print(f"{name}: {len(texts)} chunks, {len(vectors)} vectors")


if __name__ == "__main__":
    main()
