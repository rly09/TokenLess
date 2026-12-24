"""`tokenless-mcp --allow FOLDER`: start the server on stdin and stdout.

Parser processes import this module when they start, so it loads the rest only when needed.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tokenless_mcp.service import DocumentService


def main(arguments: Sequence[str] | None = None) -> int:
    from tokenless_core import TokenlessError

    options = _parser().parse_args(arguments)
    logging.basicConfig(  # to stderr: stdout belongs to the protocol
        level=logging.WARNING, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    if options.verbose:
        logging.getLogger("tokenless").setLevel(logging.INFO)
    try:
        service = _service(options)
    except TokenlessError as error:
        sys.stderr.write(f"{error.code.value}: {error.message}\n")
        return 1
    if options.check:
        sys.stdout.write(_summary(service))
        return 0
    from tokenless_mcp.server import run_stdio

    return run_stdio(service)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokenless-mcp",
        description="Local MCP server for PDFs. An AI client starts it and talks to it on stdio.",
    )
    parser.add_argument(
        "--allow",
        type=Path,
        action="append",
        default=[],
        metavar="FOLDER",
        help="folder whose PDFs may be read, with its subfolders; can be repeated; required",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("TOKENLESS_HOME", Path.home() / ".tokenless")),
        help="folder of the index, tokenizers and models (default: ~/.tokenless)",
    )
    parser.add_argument("--config", type=Path, help="TOML configuration file of the engine")
    parser.add_argument("--default-budget", type=int, default=2000, help="tokens (default: 2000)")
    parser.add_argument("--max-budget", type=int, default=20_000, help="tokens (default: 20000)")
    parser.add_argument(
        "--model",
        help="count tokens with the tokenizer of this OpenAI model (default: a labelled estimate)",
    )
    parser.add_argument(
        "--embedding-model",
        default="bge-small-en-v1.5",
        help="local model for semantic search, or 'none' (default: bge-small-en-v1.5 if installed)",
    )
    parser.add_argument(
        "--embed-limit",
        type=int,
        default=200,
        help="longest document, in passages, that gets semantic search unasked (default: 200)",
    )
    parser.add_argument(
        "--max-parsers", type=int, default=2, help="PDFs read at the same time (default: 2)"
    )
    parser.add_argument("--verbose", action="store_true", help="log events, never content")
    parser.add_argument("--check", action="store_true", help="show the settings and stop")
    return parser


def _service(options: argparse.Namespace) -> DocumentService:
    from tokenless_core import EngineConfig, load_config
    from tokenless_mcp.service import DocumentService
    from tokenless_mcp.settings import ServerSettings

    return DocumentService(
        ServerSettings(
            allowed=tuple(options.allow),
            data_dir=options.data_dir.expanduser(),
            engine=load_config(options.config) if options.config else EngineConfig(),
            default_budget=options.default_budget,
            max_budget=options.max_budget,
            token_model=options.model,
            embedding_model=None if options.embedding_model == "none" else options.embedding_model,
            embed_limit=options.embed_limit,
            max_parsers=options.max_parsers,
        )
    )


def _summary(service: DocumentService) -> str:
    settings = service.settings
    problem = service.semantic_problem()
    memory = settings.max_parsers * settings.engine.limits.max_memory_bytes // 1024**2
    lines = [
        *(f"Allowed   {folder}" for folder in service.access.folders),
        f"Data      {settings.data_dir}",
        f"Budget    {settings.default_budget} tokens, at most {settings.max_budget}",
        f"Counting  {service.counter.tokenizer_id} ({service.counter.count_type})",
        f"Search    {'keywords only. ' + problem if problem else 'keywords and meaning'}",
        f"Models    {settings.data_dir / 'models'}",
        f"Parsers   {settings.max_parsers}, together at most {memory} MiB",
        "Ready. Start without --check from an AI client.",
    ]
    return "\n".join(lines) + "\n"
