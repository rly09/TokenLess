"""Local demonstration: `python -m tokenless_core ask FILE "question" --budget 2000`."""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from tokenless_core.config import EngineConfig, load_config
from tokenless_core.engine import METHODS, ContextEngine, ContextResult
from tokenless_core.errors import TokenlessError
from tokenless_core.indexing import DocumentIndex, IndexStore
from tokenless_core.retrieval.embeddings import MODELS, load_embedding_model
from tokenless_core.selection import Status, TokenBudget
from tokenless_core.tokenizers import EstimatedCounter, TiktokenCounter, TokenCounter

_EXIT_CODES = {Status.OK: 0, Status.PARTIAL: 0, Status.NO_MATCH: 3, Status.BUDGET_INSUFFICIENT: 4}


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    # Windows uses an old code page for files and pipes, which lacks many characters of PDFs.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return int(options.run(options))
    except TokenlessError as error:
        sys.stderr.write(f"{error.code.value}: {error.message}\n")
        return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tokenless", description="Local PDF context engine")
    commands = parser.add_subparsers(required=True)

    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("file", type=Path, help="PDF file; it is only read")
    shared.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("TOKENLESS_HOME", Path.home() / ".tokenless")),
        help="folder of the index, tokenizers and models (default: ~/.tokenless)",
    )
    shared.add_argument("--config", type=Path, help="TOML configuration file")

    index = commands.add_parser("index", parents=[shared], help="build or check the index")
    index.set_defaults(run=_index)

    delete = commands.add_parser("delete", parents=[shared], help="delete the index of a PDF")
    delete.set_defaults(run=_delete)

    ask = commands.add_parser("ask", parents=[shared], help="select the context for a question")
    ask.add_argument("question")
    ask.add_argument("--budget", type=int, default=2000, help="tokens for the whole prompt")
    ask.add_argument("--method", choices=METHODS, default="bm25")
    ask.add_argument("--model", default="gpt-5", help="model whose tokenizer counts the tokens")
    ask.add_argument(
        "--estimate", action="store_true", help="approximate counts, for models without a tokenizer"
    )
    ask.add_argument("--embedding-model", choices=sorted(MODELS), default="bge-small-en-v1.5")
    ask.add_argument("--json", action="store_true", help="complete result as JSON")
    ask.add_argument("--prompt", action="store_true", help="only the finished prompt")
    ask.set_defaults(run=_ask)
    return parser


def _engine(options: argparse.Namespace, embedding_model: str = "") -> ContextEngine:
    config = load_config(options.config) if options.config else EngineConfig()
    return ContextEngine(
        IndexStore(options.data_dir / "index.sqlite3"),
        config,
        embedder=lambda: load_embedding_model(embedding_model, options.data_dir / "models"),
    )


def _index(options: argparse.Namespace) -> int:
    started = time.perf_counter()
    index = _engine(options).index(options.file)
    seconds = time.perf_counter() - started
    sys.stdout.write(f"{len(index.pages)} pages, {len(index.chunks)} chunks, {seconds:.2f} s\n")
    return 0


def _delete(options: argparse.Namespace) -> int:
    count = _engine(options).delete(options.file)
    sys.stdout.write(f"{count} index(es) deleted. The PDF was not changed.\n")
    return 0


def _ask(options: argparse.Namespace) -> int:
    counter: TokenCounter = (
        EstimatedCounter()
        if options.estimate
        else TiktokenCounter(options.model, options.data_dir / "tokenizers")
    )
    engine = _engine(options, options.embedding_model)
    started = time.perf_counter()
    index = engine.index(options.file)
    indexed = time.perf_counter()
    result = engine.build_context(
        index, options.question, counter, TokenBudget(options.budget), options.method
    )
    finished = time.perf_counter()
    if options.json:
        sys.stdout.write(json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n")
    elif options.prompt:
        sys.stdout.write(result.prompt + "\n")
    else:
        sys.stdout.write(_summary(result, index, indexed - started, finished - indexed))
    return _EXIT_CODES[result.status]


def _summary(
    result: ContextResult, index: DocumentIndex, index_time: float, query_time: float
) -> str:
    lines = [result.context, "", "-" * 60] if result.context else []
    lines.append(f"Status      {result.status.value} ({result.method})")
    if result.context:
        lines.append(f"Pages       {', '.join(map(str, result.pages))} of {len(index.pages)}")
    lines.append(f"Document    {result.document_tokens:,} tokens (all extracted text)")
    if result.context:
        lines.append(
            f"Context     {result.context_tokens:,} tokens, {result.reduction_percent:.1f} % less"
        )
        lines.append(
            f"Prompt      {result.prompt_tokens:,} tokens with question and instructions, "
            f"budget {result.budget_tokens:,}"
        )
    lines.append(f"Counted by  {result.tokenizer_id}, {result.count_type}")
    lines.append(f"Time        index {index_time:.2f} s, question {query_time:.2f} s")
    for item in result.selection.omissions:
        pages = ", ".join(map(str, item.pages))
        lines.append(f"Left out    page {pages}, relevance {item.relevance:.2f} ({item.reason})")
    if result.selection.budget_needed is not None:
        lines.append(f"Needed      a budget of {result.selection.budget_needed:,} tokens")
    for warning in result.warnings:
        pages = f" Pages: {', '.join(map(str, warning.pages))}" if warning.pages else ""
        lines.append(f"Warning     {warning.code}: {warning.message}{pages}")
    return "\n".join(lines) + "\n"
