"""`tokenless pack`: create, inspect, export, import and verify context packs."""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from tokenless_context.caution import cautions
from tokenless_context.codec import dumps, to_dict
from tokenless_context.errors import PackError, PackErrorCode, invalid
from tokenless_context.evidence import add_document_evidence, check_evidence, quoted_from_others
from tokenless_context.files import read_limited, read_pack, write_new
from tokenless_context.form import REQUEST, FormReply, add_reply, parse_reply
from tokenless_context.model import (
    DECISION,
    DONE,
    FACT,
    GOAL,
    NEXT_STEP,
    NOTE,
    OPEN_QUESTION,
    REQUIREMENT,
    Origin,
    Pack,
    PackBuilder,
)
from tokenless_context.render import render_pack, to_markdown
from tokenless_context.store import DEFAULT_SPACE, FILE_NAME, OnConflict, PackStore
from tokenless_core import (
    ContextEngine,
    EstimatedCounter,
    IndexStore,
    Status,
    TiktokenCounter,
    TokenBudget,
    TokenCounter,
    TokenlessError,
    default_data_dir,
    load_embedding_model,
)
from tokenless_core.integration import MODELS

_NOTHING_FOUND = 3
_BUDGET_TOO_SMALL = 4
_STATEMENTS = (GOAL, REQUIREMENT, DECISION, OPEN_QUESTION, NEXT_STEP, FACT, NOTE)
_ID_START = re.compile(r"[0-9a-f-]{4,36}")
# Escape sequences could change what a terminal shows, and other marks reorder the text.
_UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    if isinstance(sys.stdout, io.TextIOWrapper) and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    try:
        return int(options.run(options))
    except (PackError, TokenlessError) as error:
        sys.stderr.write(f"{error.code.value}: {error.message}\n")
        if error.code is PackErrorCode.PACK_EXISTS and options.run is _import:
            sys.stderr.write("Use --copy to add it as a new pack, or --replace to replace yours.\n")
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("Stopped.\n")
        return 130


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokenless pack",
        description="Context packs: carry the state of a task, with evidence, between AI tools",
    )
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    data = argparse.ArgumentParser(add_help=False)
    data.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir(),
        help="folder of the packs and the index (default: $TOKENLESS_HOME or ~/.tokenless)",
    )
    counting = argparse.ArgumentParser(add_help=False)
    counting.add_argument(
        "--model",
        help="count tokens with the tokenizer of this OpenAI model (default: a labelled estimate)",
    )
    space = argparse.ArgumentParser(add_help=False)
    space.add_argument(
        "--space", default=DEFAULT_SPACE, help=f"group of the pack (default: {DEFAULT_SPACE})"
    )
    content = argparse.ArgumentParser(add_help=False)
    for kind in _STATEMENTS:
        content.add_argument(
            f"--{kind.replace('_', '-')}",
            action="append",
            default=[],
            metavar="TEXT",
            help="can be repeated",
        )
    content.add_argument(
        "--form",
        type=Path,
        metavar="FILE",
        help="reply of an AI to the text of `tokenless pack form`; - reads standard input",
    )
    content.add_argument("--platform", help="where the reply comes from, such as chatgpt")
    content.add_argument("--pdf", type=Path, metavar="FILE", help="quote passages from this PDF")
    content.add_argument(
        "--question", action="append", default=[], help="what to look for in the PDF; repeatable"
    )
    content.add_argument(
        "--evidence-budget", type=int, default=2000, help="tokens per question (default: 2000)"
    )
    content.add_argument("--method", choices=("bm25", "semantic", "hybrid"), default="bm25")
    content.add_argument("--embedding-model", choices=sorted(MODELS), default="bge-small-en-v1.5")

    create = commands.add_parser(
        "create", parents=[data, space, content, counting], help="create a pack"
    )
    create.add_argument("--title", help="needed, unless the form has one")
    create.set_defaults(run=_create)

    add = commands.add_parser(
        "add", parents=[data, content, counting], help="add to a pack, as a new revision"
    )
    add.add_argument("pack", metavar="ID")
    add.add_argument(
        "--supersedes",
        action="append",
        default=[],
        metavar="ENTRY",
        help="entry that the one new statement replaces; it stays visible in the pack",
    )
    add.add_argument("--done", action="append", default=[], metavar="ENTRY", help="mark as done")
    add.set_defaults(run=_add)

    form = commands.add_parser("form", help="show the request that makes an AI fill in a pack")
    form.set_defaults(run=_form)

    listing = commands.add_parser("list", parents=[data], help="list the stored packs")
    listing.add_argument("--space", help="only this group")
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(run=_list)

    target = argparse.ArgumentParser(add_help=False)
    target.add_argument("pack", metavar="ID_OR_FILE", help="start of the ID, or a pack file")

    inspect = commands.add_parser(
        "inspect", parents=[data, target], help="show everything in a pack"
    )
    inspect.add_argument("--json", action="store_true", help="the pack as JSON")
    inspect.set_defaults(run=_inspect)

    verify = commands.add_parser(
        "verify", parents=[data, target], help="check form and digest, and quotes against a PDF"
    )
    verify.add_argument("--pdf", type=Path, action="append", default=[], metavar="FILE")
    verify.set_defaults(run=_verify)

    render = commands.add_parser(
        "render", parents=[data, target, counting], help="text for an AI tool, within a budget"
    )
    render.add_argument("--budget", type=int, default=4000, help="tokens (default: 4000)")
    render.add_argument("--question", help="what matters now; decides what is left out")
    render.add_argument("--out", type=Path, metavar="FILE", help="default: standard output")
    render.set_defaults(run=_render)

    export = commands.add_parser("export", parents=[data, target], help="write a pack to a file")
    export.add_argument("--out", type=Path, required=True, metavar="FILE")
    export.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="json can be imported again, markdown is for reading (default: json)",
    )
    export.set_defaults(run=_export)

    importing = commands.add_parser(
        "import", parents=[data, space], help="check a pack file and store it"
    )
    importing.add_argument("file", type=Path)
    conflict = importing.add_mutually_exclusive_group()
    conflict.add_argument(
        "--copy", action="store_true", help="if you have another version, add this as a new pack"
    )
    conflict.add_argument(
        "--replace", action="store_true", help="if you have another version, replace it"
    )
    importing.set_defaults(run=_import)

    delete = commands.add_parser("delete", parents=[data], help="delete a stored pack")
    delete.add_argument("pack", metavar="ID")
    delete.set_defaults(run=_delete)
    return parser


# --- Commands ---


def _create(options: argparse.Namespace) -> int:
    reply = _reply(options)
    title = options.title or (reply.title if reply else None)
    if not title:
        raise invalid("Give the pack a title with --title.")
    builder = PackBuilder(title)
    if code := _fill(builder, options, reply):
        return code
    pack = builder.build()
    _store(options).create(pack, options.space)
    _say(f"Created {pack.id}\n{_summary(pack)}")
    _warn(pack)
    return 0


def _add(options: argparse.Namespace) -> int:
    store = _store(options)
    base = store.load(store.find(options.pack))
    builder = PackBuilder(base=base)
    statements = sum(len(getattr(options, kind)) for kind in _STATEMENTS)
    if options.supersedes and statements != 1:
        raise invalid("--supersedes needs exactly one new statement.")
    for entry in options.done:
        builder.set_status(entry, DONE)
    if code := _fill(builder, options, _reply(options), options.supersedes):
        return code
    pack = builder.build()
    if (pack.entries, pack.evidence) == (base.entries, base.evidence):
        raise invalid("There is nothing to add.")
    store.update(pack)
    _say(f"Saved {pack.id}, revision {pack.revision}\n{_summary(pack)}")
    _warn(pack)
    return 0


def _form(_: argparse.Namespace) -> int:
    _say(REQUEST)
    return 0


def _list(options: argparse.Namespace) -> int:
    found = _store(options).summaries([options.space] if options.space else None)
    if options.json:
        names = ("id", "space", "revision", "title", "updated_at")
        _say_json([{name: getattr(item, name) for name in names} for item in found])
        return 0
    for item in found:
        _say(f"{item.id}  {item.updated_at}  {item.space}  r{item.revision}  {item.title}")
    if not found:
        _say("There are no packs. Create one with: tokenless pack create --title ...")
    return 0


def _inspect(options: argparse.Namespace) -> int:
    pack = _open(options)
    if options.json:
        _say_json(to_dict(pack))
    else:
        _say(to_markdown(pack))
    _warn(pack)
    return 0


def _verify(options: argparse.Namespace) -> int:
    pack = _open(options)  # form, links and digest are checked here
    _say(f"Form and digest: OK\n{_summary(pack)}")
    failed = False
    unconfirmed = {item.id for item in pack.evidence}
    for path in options.pdf:
        index = _engine(options).index(path)
        checks = check_evidence(pack, index)
        missing = [check for check in checks if not check.found]
        _say(f"{path.name}: {len(checks) - len(missing)} of {len(checks)} quotes found")
        for check in missing:
            _say(f"  NOT FOUND: {check.evidence}, page {check.page}")
        failed = failed or bool(missing)
        unconfirmed &= {item.id for item in quoted_from_others(pack, index)}
    if unconfirmed:
        _say(f"Evidence not compared with its source: {len(unconfirmed)} (use --pdf)")
    _say("The digest shows damage. It does not show who wrote the pack.")
    _warn(pack)
    return 1 if failed else 0


def _render(options: argparse.Namespace) -> int:
    pack = _open(options)
    counter = _counter(options)
    result = render_pack(pack, counter, TokenBudget(options.budget), options.question)
    if result.status is Status.BUDGET_INSUFFICIENT:
        sys.stderr.write(
            "The goal, requirements and decisions do not fit. "
            f"They need --budget {result.budget_needed}.\n"
        )
        return _BUDGET_TOO_SMALL
    if options.out:
        write_new(options.out, result.text + "\n")
    elif sys.stdout.isatty():
        _say(result.text)
    else:
        sys.stdout.write(result.text + "\n")
    sys.stderr.write(
        f"{result.tokens} tokens of {result.budget}, counted with {result.tokenizer_id} "
        f"({result.count_type})\n"
    )
    by_budget = [item for item in result.left_out if item.reason == "budget"]
    if by_budget:
        names = ", ".join(f"{item.id} ({item.kind})" for item in by_budget[:20])
        more = f" and {len(by_budget) - 20} more" if len(by_budget) > 20 else ""
        sys.stderr.write(
            f"Left out: {names}{more}. --budget {result.budget_needed} would hold everything.\n"
        )
    _warn(pack)
    return 0


def _export(options: argparse.Namespace) -> int:
    pack = _open(options)
    write_new(options.out, dumps(pack) if options.format == "json" else to_markdown(pack))
    _say(f"Written to {options.out}. It contains the text of the pack, without encryption.")
    _warn(pack)
    return 0


def _import(options: argparse.Namespace) -> int:
    pack = read_pack(options.file)
    choice = OnConflict.REFUSE
    if options.copy:
        choice = OnConflict.COPY
    elif options.replace:
        choice = OnConflict.REPLACE
    done = _store(options).import_pack(pack, options.space, choice)
    words = {
        "added": "Imported",
        "unchanged": "Already stored, nothing changed:",
        "copied": "Imported as a new pack",
        "replaced": "Replaced your version of",
    }
    _say(f"{words[done.outcome]} {done.pack.id}\n{_summary(done.pack)}")
    _warn(done.pack)
    return 0


def _delete(options: argparse.Namespace) -> int:
    store = _store(options)
    pack_id = store.find(options.pack)
    store.delete(pack_id)
    _say(f"Deleted {pack_id}. Exported files are not affected.")
    return 0


# --- Parts ---


def _fill(
    builder: PackBuilder,
    options: argparse.Namespace,
    reply: FormReply | None,
    supersedes: Sequence[str] = (),
) -> int:
    """Returns an exit code if something that was asked for could not be found."""
    origin = Origin("user", "command_line")
    for kind in _STATEMENTS:
        for text in getattr(options, kind):
            builder.add_entry(kind, text, origin, supersedes=supersedes)
    if reply:
        add_reply(builder, reply, platform=options.platform)
    if bool(options.pdf) != bool(options.question):
        raise invalid("--pdf and --question belong together.")
    if not options.pdf:
        return 0
    engine = _engine(options)
    index = engine.index(options.pdf)
    counter = _counter(options)
    for question in options.question:
        budget = TokenBudget(options.evidence_budget)
        result = engine.build_context(index, question, counter, budget, options.method)
        if result.status is Status.NO_MATCH:
            sys.stderr.write("Nothing in the PDF matches a question. Nothing was saved.\n")
            return _NOTHING_FOUND
        if result.status is Status.BUDGET_INSUFFICIENT:
            needed = result.selection.budget_needed
            sys.stderr.write(
                f"The best passage needs --evidence-budget {needed}. Nothing was saved.\n"
            )
            return _BUDGET_TOO_SMALL
        for warning in result.warnings:
            sys.stderr.write(f"Warning: {warning.code}: {warning.message}\n")
        add_document_evidence(builder, index, result, options.pdf.name)
    return 0


def _reply(options: argparse.Namespace) -> FormReply | None:
    if options.form is None:
        return None
    try:
        if str(options.form) == "-":
            if isinstance(sys.stdin, io.TextIOWrapper):
                sys.stdin.reconfigure(encoding="utf-8-sig")  # Windows has another default
            text = sys.stdin.read()
        else:
            text = read_limited(options.form).decode("utf-8-sig")
    except UnicodeDecodeError:
        raise invalid("The reply is not UTF-8 text.") from None
    reply = parse_reply(text)
    if not reply.drafts:
        raise invalid("The reply contains nothing for a pack.")
    if reply.unknown_headings:
        names = _safe(", ".join(f'"{name[:60]}"' for name in reply.unknown_headings[:5]))
        more = len(reply.unknown_headings) - 5
        sys.stderr.write(
            f"Warning: the form has no section {names}{f' and {more} more' if more > 0 else ''}. "
            "The text below becomes notes, which can be left out when the budget is small. "
            "Add what must stay with --requirement or --decision.\n"
        )
    return reply


def _open(options: argparse.Namespace) -> Pack:
    """A stored pack or a file. Something that looks like an ID is an ID."""
    if _ID_START.fullmatch(options.pack):
        store = _store(options)
        return store.load(store.find(options.pack))
    return read_pack(Path(options.pack))


def _store(options: argparse.Namespace) -> PackStore:
    return PackStore(options.data_dir / FILE_NAME)


def _engine(options: argparse.Namespace) -> ContextEngine:
    folder = options.data_dir
    name = getattr(options, "embedding_model", "")
    return ContextEngine(
        IndexStore(folder / "index.sqlite3"),
        embedder=lambda: load_embedding_model(name, folder / "models"),
    )


def _counter(options: argparse.Namespace) -> TokenCounter:
    if options.model:
        return TiktokenCounter(options.model, options.data_dir / "tokenizers")
    return EstimatedCounter()


def _summary(pack: Pack) -> str:
    return (
        f"{pack.title}\nRevision {pack.revision}, entries: {len(pack.entries)}, "
        f"evidence: {len(pack.evidence)}, sources: {len(pack.sources)}"
    )


def _warn(pack: Pack) -> None:
    for caution in cautions(pack):
        sys.stderr.write(f"Warning: {caution}\n")


def _safe(text: str) -> str:
    return _UNSAFE.sub(lambda m: f"\\u{ord(m[0]):04x}", text)


def _say(text: str) -> None:
    safe = _safe(text)
    sys.stdout.write(safe if safe.endswith("\n") else safe + "\n")


def _say_json(value: object) -> None:
    """The escapes of `_say` are also valid inside JSON texts."""
    _say(json.dumps(value, ensure_ascii=False, indent=2))
