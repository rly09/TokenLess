"""Compare the full text, truncation, BM25, semantic and hybrid retrieval on verified questions.

    cd research && ../.venv/bin/python -m retrieval.benchmark --split development

Evidence is a short anchor on a page, checked in the text of an independent parser (PyMuPDF,
development only). An anchor that our own extraction lacks counts as a miss.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

import pymupdf

from retrieval.metrics import (
    Question,
    cites_right_page,
    interval,
    load_questions,
    ndcg_at,
    normalize,
    precision_at,
    recall_at,
    reciprocal_rank,
    trigrams,
)
from tokenless_core import ContextEngine, IndexStore, TokenBudget
from tokenless_core.chunking import Span
from tokenless_core.config import EngineConfig, load_config
from tokenless_core.indexing import DocumentIndex
from tokenless_core.retrieval.embeddings import load_embedding_model
from tokenless_core.selection.render import render_prompt
from tokenless_core.tokenizers import TiktokenCounter

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache"
QUESTIONS = Path(__file__).with_name("questions.jsonl")
CORRECTIONS = Path(__file__).with_name("evidence_corrections.json")
RESULTS = Path(__file__).with_name("results")
BUDGETS = (1000, 2000, 4000)
CUTOFFS = (1, 3, 5, 10, 20)
METHODS = (
    ("bm25", None),
    ("semantic", "bge-small-en-v1.5"),
    ("semantic", "all-MiniLM-L6-v2"),
    ("hybrid", "bge-small-en-v1.5"),
    ("hybrid", "all-MiniLM-L6-v2"),
)
Row = dict[str, Any]


def label(method: str, model: str | None) -> str:
    return f"{method}:{model}" if model else method


def by_page(parts: Sequence[tuple[int, str]]) -> dict[int, str]:
    pages: defaultdict[int, list[str]] = defaultdict(list)
    for number, text in parts:
        pages[number].append(text)
    return {number: normalize(" ".join(texts)) for number, texts in pages.items()}


def span_pages(spans: Sequence[Span]) -> dict[int, str]:
    return by_page([(span.page_number, span.text) for span in spans])


def truncated(
    index: DocumentIndex, question: str, counter: TiktokenCounter, budget: TokenBudget
) -> tuple[dict[int, str], int]:
    """The start of the extracted text, as much as fits in the same prompt."""
    text = index.raw_text
    limit = budget.available(counter.count_type)

    def size(end: int) -> int:
        return counter.count(render_prompt(text[:end], question, index.content_hash))

    low, high = 0, min(len(text), 12 * limit)
    while low < high:
        middle = (low + high + 1) // 2
        low, high = (middle, high) if size(middle) <= limit else (low, middle - 1)
    parts, left = [], low
    for page in index.pages:
        parts.append((page.number, page.raw_text[: max(0, left)]))
        left -= len(page.raw_text) + 1
    return by_page(parts), size(low)


def evaluate(name: str, questions: list[Question], config: EngineConfig) -> Row:
    path = next((CACHE / "corpus").rglob(f"{name}.pdf"))
    store = CACHE / "benchmark" / f"{name}.sqlite3"
    store.parent.mkdir(parents=True, exist_ok=True)
    engines = {
        model: ContextEngine(
            IndexStore(store),
            config,
            embedder=lambda model=model: load_embedding_model(  # type: ignore[misc]
                model or "", CACHE / "models"
            ),
        )
        for model in {model for _, model in METHODS}
    }
    counter = TiktokenCounter("gpt-5", CACHE / "tokenizers")
    started = time.perf_counter()
    index = engines[None].index(path)
    row: Row = {
        "document": name,
        "pages": len(index.pages),
        "chunks": len(index.chunks),
        "document_tokens": engines[None].document_tokens(index, counter),
        "index_seconds": round(time.perf_counter() - started, 2),
        "questions": [],
    }
    with pymupdf.open(path) as pdf:
        reference = {number: trigrams(page.get_text()) for number, page in enumerate(pdf, 1)}
    full = by_page([(page.number, page.raw_text) for page in index.pages])
    chunk_pages = [span_pages((*chunk.spans, *chunk.notes)) for chunk in index.chunks]
    for model, engine in engines.items():
        if model:
            started = time.perf_counter()
            engine.rank(index, "warm up", "semantic")
            row[f"embed_seconds:{model}"] = round(time.perf_counter() - started, 2)

    for question in questions:
        chunk_groups = [question.groups_found(pages) for pages in chunk_pages]
        relevant = sum(1 for found in chunk_groups if found)
        groups = len(question.evidence)
        record: Row = {"id": question.id, "type": question.type, "groups": groups, "methods": {}}
        record["full"] = {
            "coverage": len(question.groups_found(full)) / groups if groups else None,
            "tokens": counter.count(render_prompt(index.raw_text, question.text, "0" * 8)),
        }
        record["truncation"] = {}
        for size in BUDGETS:
            pages, tokens = truncated(index, question.text, counter, TokenBudget(size))
            record["truncation"][size] = {
                "coverage": len(question.groups_found(pages)) / groups if groups else None,
                "tokens": tokens,
            }
        for method, model in METHODS:
            engine = engines[model]
            started = time.perf_counter()
            hits = engine.rank(index, question.text, method, 20).hits
            result: Row = {"rank_ms": round(1000 * (time.perf_counter() - started), 1)}
            ranked = [chunk_groups[hit.chunk] for hit in hits]
            if groups:
                result["recall"] = {k: recall_at(ranked, groups, k) for k in CUTOFFS}
                result["precision"] = {k: precision_at(ranked, k) for k in CUTOFFS}
                result["mrr"] = reciprocal_rank(ranked)
                result["ndcg10"] = ndcg_at(ranked, relevant, 10)
            result["budgets"] = {}
            for size in BUDGETS:
                started = time.perf_counter()
                answer = engine.build_context(
                    index, question.text, counter, TokenBudget(size), method
                )
                elapsed = 1000 * (time.perf_counter() - started)
                sources = answer.selection.rendered.sources
                pages = by_page([(s.page_number, s.text) for s in sources])
                chosen = answer.selection.chunks
                cited = [cites_right_page(s.text, s.page_number, reference) for s in sources]
                result["budgets"][size] = {
                    "status": answer.status.value,
                    "coverage": len(question.groups_found(pages)) / groups if groups else None,
                    "tokens": answer.prompt_tokens,
                    "context_tokens": answer.context_tokens,
                    "chunk_precision": sum(1 for c in chosen if chunk_groups[c]) / len(chosen)
                    if groups and chosen
                    else None,
                    "sources": len(cited),
                    "sources_right": sum(cited),
                    "low_confidence": not chosen
                    or any(w.code == "LOW_RETRIEVAL_CONFIDENCE" for w in answer.warnings),
                    "ms": round(elapsed, 1),
                }
            record["methods"][label(method, model)] = result
        row["questions"].append(record)
    row["index_bytes"] = store.stat().st_size
    return row


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _ranking(name: str, metric: str, k: int | None, question: Row) -> float:
    value = question["methods"][name][metric]
    return float(value if k is None else value[k])


def _cell(name: str, size: int, question: Row) -> Row:
    cells: dict[int, Row] = (
        question[name] if name == "truncation" else question["methods"][name]["budgets"]
    )
    return cells[size]


def _coverage(name: str, size: int, question: Row) -> float:
    return float(_cell(name, size, question)["coverage"])


def summarize(rows: list[Row]) -> str:
    answerable = [(r, q) for r in rows for q in r["questions"] if q["groups"]]
    others = [q for r in rows for q in r["questions"] if not q["groups"]]
    names = [label(method, model) for method, model in METHODS]
    out = [f"{len(rows)} documents, {len(answerable)} answerable, {len(others)} unanswerable", ""]

    def grouped(pick: Callable[[Row], float]) -> dict[str, list[float]]:
        values: defaultdict[str, list[float]] = defaultdict(list)
        for row, question in answerable:
            values[row["document"]].append(pick(question))
        return values

    def shown(pick: Callable[[Row], float]) -> str:
        values = grouped(pick)
        low, high = interval(values)
        return f"{mean([v for vs in values.values() for v in vs]):.3f} [{low:.2f}, {high:.2f}]"

    out += ["## Ranking", "", "| Method | R@1 | R@3 | R@5 | R@10 | R@20 | P@5 | MRR | nDCG@10 |"]
    out.append("|" + "---|" * 9)
    for name in names:
        ms = [q["methods"][name] for _, q in answerable]
        cells = [f"{mean([m['recall'][k] for m in ms]):.3f}" for k in CUTOFFS]
        cells[2] = shown(partial(_ranking, name, "recall", 5))
        cells.append(f"{mean([m['precision'][5] for m in ms]):.3f}")
        cells.append(shown(partial(_ranking, name, "mrr", None)))
        cells.append(f"{mean([m['ndcg10'] for m in ms]):.3f}")
        out.append(f"| {name} | " + " | ".join(cells) + " |")

    out += ["", "## Context", ""]
    out.append(
        "| Method | Budget | Evidence coverage | Fully covered | Mean prompt tokens "
        "| Reduction, mean | Chunk precision | Citations right |"
    )
    out.append("|" + "---|" * 8)
    full = mean([q["full"]["tokens"] for _, q in answerable])
    complete = mean([float(q["full"]["coverage"] == 1) for _, q in answerable])
    out.append(
        f"| full text | none | {shown(lambda q: q['full']['coverage'])} | {complete:.3f} "
        f"| {full:,.0f} | 0 % | | |"
    )
    for name in ("truncation", *names):
        for size in BUDGETS:
            cs = [_cell(name, size, q) for _, q in answerable]
            saved = mean(
                [
                    100 * (1 - _cell(name, size, q)["tokens"] / q["full"]["tokens"])
                    for _, q in answerable
                ]
            )
            line = (
                f"| {name} | {size} | {shown(partial(_coverage, name, size))} "
                f"| {mean([float(c['coverage'] == 1) for c in cs]):.3f} "
                f"| {mean([c['tokens'] for c in cs]):,.0f} | {saved:.1f} % |"
            )
            if name == "truncation":
                line += " | |"
            else:
                precise = [c["chunk_precision"] for c in cs if c["chunk_precision"] is not None]
                right, total = sum(c["sources_right"] for c in cs), sum(c["sources"] for c in cs)
                line += f" {mean(precise):.3f} | {right}/{total} |"
            out.append(line)

    out += ["", "## Coverage by question type, budget 2000", ""]
    types = sorted({q["type"] for _, q in answerable})
    out += ["| Type | n | " + " | ".join(names) + " |", "|" + "---|" * (2 + len(names))]
    for kind in types:
        qs = [q for _, q in answerable if q["type"] == kind]
        cells = [
            f"{mean([q['methods'][name]['budgets'][2000]['coverage'] for q in qs]):.2f}"
            for name in names
        ]
        out.append(f"| {kind} | {len(qs)} | " + " | ".join(cells) + " |")

    out += ["", "## Low-confidence signal, budget 2000", ""]
    out += ["| Method | Unanswerable, warned | Answerable, warned |", "|---|---|---|"]
    for name in names:
        flags = [
            sum(q["methods"][name]["budgets"][2000]["low_confidence"] for q in qs)
            for qs in (others, [q for _, q in answerable])
        ]
        out.append(f"| {name} | {flags[0]}/{len(others)} | {flags[1]}/{len(answerable)} |")

    out += ["", "## Time", "", "| Method | Rank, median ms | Context at 2000, median ms |"]
    out.append("|---|---|---|")
    for name in names:
        ms = [q["methods"][name] for r in rows for q in r["questions"]]
        out.append(
            f"| {name} | {statistics.median(m['rank_ms'] for m in ms):.1f} "
            f"| {statistics.median(m['budgets'][2000]['ms'] for m in ms):.1f} |"
        )
    return "\n".join(out) + "\n"


def misses(rows: list[Row], questions: Mapping[str, Question], name: str, size: int) -> str:
    lines = []
    for row in rows:
        for q in row["questions"]:
            if q["groups"] and q["methods"][name]["budgets"][size]["coverage"] < 1:
                recall = q["methods"][name]["recall"]
                lines.append(
                    f"{q['id']} [{q['type']}] full={q['full']['coverage']:.1f} "
                    f"R@5={recall[5]:.1f} R@20={recall[20]:.1f} {questions[q['id']].text}"
                )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("development", "test"), default="development")
    parser.add_argument("--config", type=Path)
    parser.add_argument(
        "--original-scoring", action="store_true", help="without evidence_corrections.json"
    )
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--save", help="name of the result files; nothing is saved without it")
    parser.add_argument("--misses", help="list the questions that this method does not cover")
    options = parser.parse_args()
    config = load_config(options.config) if options.config else EngineConfig()
    corrections = None if options.original_scoring else CORRECTIONS
    questions = [q for q in load_questions(QUESTIONS, corrections) if q.split == options.split]
    documents: defaultdict[str, list[Question]] = defaultdict(list)
    for question in questions:
        documents[question.document].append(question)
    with ProcessPoolExecutor(options.workers) as pool:
        jobs = [pool.submit(evaluate, n, qs, config) for n, qs in documents.items()]
        rows = [job.result() for job in jobs]
    summary = summarize(rows)
    print(summary)
    if options.misses:
        print(misses(rows, {q.id: q for q in questions}, options.misses, 2000))
    if options.save:
        RESULTS.mkdir(exist_ok=True)
        details = {"python": platform.python_version(), "machine": platform.machine()}
        content = {
            "environment": details,
            "split": options.split,
            "scoring": "original" if options.original_scoring else "corrected",
            "documents": rows,
        }
        (RESULTS / f"{options.save}.json").write_text(
            json.dumps(content, separators=(",", ":")) + "\n"
        )
        (RESULTS / f"{options.save}.md").write_text(summary)


if __name__ == "__main__":
    main()
