"""How well can the engine tell that a document has no answer? Development questions only.

    cd research && ../.venv/bin/python -m retrieval.confidence

Compares the present warning (share of the question's terms in the context) with the cosine
similarity of the best chunk. It reads no test question, so that nothing is tuned on them.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from retrieval.benchmark import CACHE, QUESTIONS, RESULTS
from retrieval.metrics import load_questions
from tokenless_core import ContextEngine, IndexStore, TokenBudget
from tokenless_core.config import EngineConfig
from tokenless_core.retrieval.embeddings import load_embedding_model
from tokenless_core.tokenizers import TiktokenCounter

MODEL = "bge-small-en-v1.5"
UNANSWERABLE = Path(__file__).with_name("unanswerable_development.jsonl")
METHODS = ("bm25", "semantic", "hybrid")


def area(positive: list[float], negative: list[float]) -> float:
    """Chance that an answerable question scores higher than an unanswerable one."""
    wins = sum((p > n) + 0.5 * (p == n) for p in positive for n in negative)
    return wins / (len(positive) * len(negative))


def collect() -> list[dict[str, Any]]:
    questions = [
        (q.document, q.text, q.answerable, "old")
        for q in load_questions(QUESTIONS)
        if q.split == "development"
    ]
    for line in UNANSWERABLE.read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        questions.append((item["document"], item["question"], False, "new"))
    documents: defaultdict[str, list[tuple[str, bool, str]]] = defaultdict(list)
    for document, text, answerable, origin in questions:
        documents[document].append((text, answerable, origin))

    provider = load_embedding_model(MODEL, CACHE / "models")
    counter = TiktokenCounter("gpt-5", CACHE / "tokenizers")
    minimum = EngineConfig().selection.min_confidence
    rows = []
    for name, group in documents.items():
        store = IndexStore(CACHE / "benchmark" / f"{name}.sqlite3")
        engine = ContextEngine(store, EngineConfig(), embedder=lambda: provider)
        index = engine.index(next((CACHE / "corpus").rglob(f"{name}.pdf")))
        for text, answerable, origin in group:
            row: dict[str, Any] = {"answerable": answerable, "origin": origin}
            for method in METHODS:
                result = engine.build_context(index, text, counter, TokenBudget(2000), method)
                row[method] = result.selection.coverage
                row[f"{method}_warns"] = (
                    not result.selection.chunks or result.selection.coverage < minimum
                )
            query = provider.embed_query(text)
            vectors = store.load_vectors(index.key, provider.model_id) or []
            row["cosine"] = max(
                sum(a * b for a, b in zip(query, window, strict=True))
                for windows in vectors
                for window in windows
            )
            rows.append(row)
    return rows


def main() -> None:
    rows = collect()
    yes = [r for r in rows if r["answerable"]]
    no = [r for r in rows if not r["answerable"]]
    out = [
        "# Can the engine tell that a document has no answer?",
        "",
        f"Development questions: {len(yes)} answerable, {len(no)} unanswerable "
        f"({sum(r['origin'] == 'new' for r in no)} of them new and close to the topic of the "
        "document). Budget 2,000. No test question was used.",
        "",
        "| Method | Old unanswerable, warned | New unanswerable, warned | Answerable, warned |",
        "|---|---|---|---|",
    ]
    for method in METHODS:
        cells = []
        for group in (
            [r for r in no if r["origin"] == "old"],
            [r for r in no if r["origin"] == "new"],
            yes,
        ):
            cells.append(f"{sum(r[f'{method}_warns'] for r in group)}/{len(group)}")
        out.append(f"| {method} | " + " | ".join(cells) + " |")
    out += ["", "| Signal | Separation (0.5 = chance, 1 = perfect) |", "|---|---|"]
    for signal in (*METHODS, "cosine"):
        name = "Cosine of the best chunk" if signal == "cosine" else f"Term coverage, {signal}"
        out.append(f"| {name} | {area([r[signal] for r in yes], [r[signal] for r in no]):.2f} |")
    text = "\n".join(out) + "\n"
    (RESULTS / "confidence.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
