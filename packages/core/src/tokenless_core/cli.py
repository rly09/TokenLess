"""The `tokenless` command. `python -m tokenless_core` is the same."""

from __future__ import annotations

import argparse
import importlib.util
import io
import json
import sys
import time
from collections.abc import Mapping, Sequence
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path

from tokenless_core import __version__
from tokenless_core.assets import DEFAULT_MODEL, DEFAULT_TOKENIZER, model_asset, tokenizer_asset
from tokenless_core.config import EngineConfig, default_data_dir, load_config
from tokenless_core.diagnostics import Check, Level, run_checks
from tokenless_core.engine import METHODS, ContextEngine, ContextResult
from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.export import build_report, check_targets, write_text
from tokenless_core.indexing import DocumentIndex, IndexStore
from tokenless_core.pipeline import ingest, optimize
from tokenless_core.reporting import build_token_report
from tokenless_core.retrieval.embeddings import MODELS, load_embedding_model
from tokenless_core.selection import Status, TokenBudget
from tokenless_core.serialization import to_markdown
from tokenless_core.tokenizers import EstimatedCounter, TiktokenCounter, TokenCounter
from tokenless_core.tokenizers.tiktoken_adapter import VOCABULARIES

_EXIT_CODES = {Status.OK: 0, Status.PARTIAL: 0, Status.NO_MATCH: 3, Status.BUDGET_INSUFFICIENT: 4}
_NONE = "none"
_OWN_COMMANDS = frozenset({"setup", "doctor", "optimize", "index", "delete", "ask"})
_COMMANDS = "tokenless.commands"  # entry points of packages that add a command, such as `pack`


def main(arguments: Sequence[str] | None = None) -> int:
    given = list(sys.argv[1:] if arguments is None else arguments)
    added = _added_commands()
    if given and given[0] in added:  # before our own parser, which does not know its options
        return int(added[given[0]].load()(given[1:]))
    options = _parser(added).parse_args(given)
    if isinstance(sys.stdout, io.TextIOWrapper) and not sys.stdout.isatty():
        # Otherwise Windows before Python 3.15 cannot write every character to a file or pipe.
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return int(options.run(options))
    except TokenlessError as error:
        sys.stderr.write(f"{error.code.value}: {error.message}\n{_hint(error, options)}")
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("Stopped.\n")
        return 130


def _added_commands() -> dict[str, EntryPoint]:
    """Commands of other installed packages. The engine knows only their names, and none of them
    can take the place of its own commands."""
    found = entry_points(group=_COMMANDS)
    return {entry.name: entry for entry in found if entry.name not in _OWN_COMMANDS}


def _hint(error: TokenlessError, options: argparse.Namespace) -> str:
    """What the engine cannot know: the options of this command."""
    if error.code not in (ErrorCode.TOKENIZER_UNAVAILABLE, ErrorCode.EMBEDDING_UNAVAILABLE):
        return ""
    hint = ""
    if options.data_dir != default_data_dir():
        hint += f'Add --data-dir "{options.data_dir}" to that command.\n'
    if error.code is ErrorCode.TOKENIZER_UNAVAILABLE:
        hint += "Or use --estimate for approximate counts, which needs no download.\n"
    return hint


def _parser(added: Mapping[str, EntryPoint]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tokenless", description="Local PDF context engine")
    parser.add_argument("--version", action="version", version=f"tokenless {__version__}")
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    data = argparse.ArgumentParser(add_help=False)
    data.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir(),
        help="folder of the index and the downloads (default: $TOKENLESS_HOME or ~/.tokenless)",
    )
    shared = argparse.ArgumentParser(add_help=False, parents=[data])
    shared.add_argument("file", type=Path, help="PDF file; it is only read")
    shared.add_argument("--config", type=Path, help="TOML configuration file")

    counting = argparse.ArgumentParser(add_help=False)
    counting.add_argument(
        "--model", default="gpt-5", help="model whose tokenizer counts the tokens"
    )
    counting.add_argument(
        "--estimate", action="store_true", help="approximate counts, for models without a tokenizer"
    )

    setup = commands.add_parser(
        "setup", parents=[data], help="download the tokenizer and search model, after asking"
    )
    setup.add_argument(
        "--tokenizer",
        choices=[*sorted(VOCABULARIES), _NONE],
        default=DEFAULT_TOKENIZER,
        help=f"default: {DEFAULT_TOKENIZER}",
    )
    setup.add_argument(
        "--embedding-model",
        choices=[*sorted(MODELS), _NONE],
        help=f"model for search by meaning (default: {DEFAULT_MODEL} if numpy is installed)",
    )
    setup.add_argument("--yes", action="store_true", help="agree to the downloads without asking")
    setup.add_argument("--dry-run", action="store_true", help="only show what would be downloaded")
    setup.set_defaults(run=_setup)

    doctor = commands.add_parser("doctor", parents=[data], help="check the installation, offline")
    doctor.add_argument("--json", action="store_true", help="the checks as JSON")
    doctor.set_defaults(run=_doctor)

    export = commands.add_parser(
        "optimize", parents=[shared, counting], help="convert a whole PDF to compact Markdown"
    )
    export.add_argument("--out", type=Path, metavar="FILE.md", help="default: standard output")
    export.add_argument(
        "--report",
        type=Path,
        metavar="FILE.json",
        help="token counts and every change, with the text that was removed or inserted",
    )
    export.add_argument("--force", action="store_true", help="replace outputs that exist")
    export.set_defaults(run=_optimize)

    index = commands.add_parser("index", parents=[shared], help="build or check the index")
    index.set_defaults(run=_index)

    delete = commands.add_parser("delete", parents=[shared], help="delete the index of a PDF")
    delete.set_defaults(run=_delete)

    ask = commands.add_parser(
        "ask", parents=[shared, counting], help="select the context for a question"
    )
    ask.add_argument("question")
    ask.add_argument("--budget", type=int, default=2000, help="tokens for the whole prompt")
    ask.add_argument("--method", choices=METHODS, default="bm25")
    ask.add_argument("--embedding-model", choices=sorted(MODELS), default=DEFAULT_MODEL)
    ask.add_argument("--json", action="store_true", help="complete result as JSON")
    ask.add_argument("--prompt", action="store_true", help="only the finished prompt")
    ask.set_defaults(run=_ask)

    for name, entry in sorted(added.items()):
        package = entry.dist.name if entry.dist else "another package"
        commands.add_parser(name, help=f"from {package}: tokenless {name} --help")
    return parser


def _setup(options: argparse.Namespace) -> int:
    from tokenless_setup.command import run  # the only code with network access

    model = options.embedding_model
    left_out = model is None and importlib.util.find_spec("numpy") is None
    if model is None:
        model = _NONE if left_out else DEFAULT_MODEL
    assets = []
    if options.tokenizer != _NONE:
        assets.append(tokenizer_asset(options.tokenizer, options.data_dir / "tokenizers"))
    if model != _NONE:
        assets.append(model_asset(model, options.data_dir / "models"))
    code = run(assets, agreed=options.yes, dry_run=options.dry_run)
    if left_out:
        sys.stdout.write(
            "Search by meaning was left out, because numpy is not installed. To add it, run\n"
            '  pip install "tokenless-core[semantic]"\nand then this command again.\n'
        )
    return code


def _doctor(options: argparse.Namespace) -> int:
    checks = run_checks(options.data_dir)
    healthy = all(check.level is not Level.PROBLEM for check in checks)
    if options.json:
        found = [
            {"name": c.name, "level": c.level.value, "detail": c.detail, "fix": c.fix}
            for c in checks
        ]
        text = json.dumps({"healthy": healthy, "checks": found}, ensure_ascii=False, indent=2)
        sys.stdout.write(text + "\n")
    else:
        sys.stdout.write("".join(map(_check_line, checks)))
        sys.stdout.write("Ready.\n" if healthy else "There are problems, see above.\n")
    return 0 if healthy else 1


def _check_line(check: Check) -> str:
    fix = f"\n{'':<26}{check.fix}" if check.fix else ""
    return f"{check.level.value:<10}{check.name:<16}{check.detail}{fix}\n"


def _optimize(options: argparse.Namespace) -> int:
    targets = [target for target in (options.out, options.report) if target is not None]
    check_targets(options.file, targets, replace=options.force)
    counter = _counter(options) if options.report else None  # fails before the work, not after it
    config = load_config(options.config) if options.config else EngineConfig()
    document = optimize(ingest(options.file, config.limits), config)
    markdown = to_markdown(document)
    if options.report and counter:
        report = build_report(document, build_token_report(document, counter))
        write_text(options.report, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if options.out:
        write_text(options.out, markdown)
        sys.stdout.write(f"{len(document.pages)} pages written to {options.out}\n")
    else:
        sys.stdout.write(markdown)
    if unread := document.source.pages_requiring_ocr:
        pages = ", ".join(map(str, unread))
        sys.stderr.write(f"Warning: pages without readable text (scanned images): {pages}\n")
    return 0


def _counter(options: argparse.Namespace) -> TokenCounter:
    if options.estimate:
        return EstimatedCounter()
    return TiktokenCounter(options.model, options.data_dir / "tokenizers")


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
    counter = _counter(options)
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
