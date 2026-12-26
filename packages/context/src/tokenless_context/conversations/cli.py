"""`tokenless chats`: import, search and delete conversations, and take messages into a pack."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path

from tokenless_context.caution import cautions
from tokenless_context.console import prepare_output, safe, say, say_json
from tokenless_context.conversations.model import (
    ASSISTANT,
    CODE,
    FILE,
    OMITTED,
    PLATFORMS,
    ROLES,
    TOOL,
    Message,
    Part,
)
from tokenless_context.conversations.packs import add_messages
from tokenless_context.conversations.retrieval import MessageHit, search
from tokenless_context.conversations.store import (
    FILE_NAME,
    ConversationStore,
    ConversationSummary,
    Filter,
    ImportReport,
)
from tokenless_context.errors import PackError, PackErrorCode, invalid
from tokenless_context.model import PackBuilder
from tokenless_context.render import render_pack
from tokenless_context.store import DEFAULT_SPACE, PackStore
from tokenless_context.store import FILE_NAME as PACKS_FILE
from tokenless_core import EstimatedCounter, TokenBudget, TokenlessError, default_data_dir

_NOTHING_FOUND = 3
_NAMES = {"user": "You", ASSISTANT: "AI", TOOL: "Tool"}
_REFERENCE = re.compile(r"([0-9a-f-]{4,36}):(\d{1,7}(?:-\d{1,7})?(?:,\d{1,7}(?:-\d{1,7})?)*)")
_SHOWN = 10  # refused conversations


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    prepare_output()
    try:
        return int(options.run(options))
    except (PackError, TokenlessError) as error:
        sys.stderr.write(f"{error.code.value}: {error.message}\n")
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("Stopped.\n")
        return 130


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokenless chats",
        description="Your exported ChatGPT and Claude conversations: search them, and take "
        "messages into a context pack. Everything stays on this computer.",
    )
    commands = parser.add_subparsers(required=True, metavar="COMMAND")
    data = argparse.ArgumentParser(add_help=False)
    data.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir(),
        help="folder of the conversations and packs (default: $TOKENLESS_HOME or ~/.tokenless)",
    )
    platform = argparse.ArgumentParser(add_help=False)
    platform.add_argument("--platform", choices=PLATFORMS)
    as_json = argparse.ArgumentParser(add_help=False)
    as_json.add_argument("--json", action="store_true")

    importing = commands.add_parser(
        "import", parents=[data], help="read an official export of ChatGPT or Claude"
    )
    importing.add_argument(
        "files", nargs="+", type=Path, metavar="FILE", help="the ZIP, or a conversations.json"
    )
    importing.set_defaults(run=_import)

    listing = commands.add_parser(
        "list", parents=[data, platform, as_json], help="list the conversations, newest first"
    )
    listing.set_defaults(run=_list)

    show = commands.add_parser("show", parents=[data, as_json], help="read a conversation")
    show.add_argument("conversation", metavar="ID")
    show.add_argument(
        "--branches", action="store_true", help="also earlier versions of messages and answers"
    )
    show.set_defaults(run=_show)

    searching = commands.add_parser(
        "search", parents=[data, platform, as_json], help="search messages and titles"
    )
    searching.add_argument("question", help='"exact words" in quotation marks come first')
    searching.add_argument("--in", dest="conversation", metavar="ID", help="one conversation")
    searching.add_argument("--role", choices=ROLES[:2], help="only your messages, or the AI's")
    searching.add_argument("--since", type=_day, metavar="YYYY-MM-DD")
    searching.add_argument("--until", type=_day, metavar="YYYY-MM-DD", help="includes this day")
    searching.add_argument("--limit", type=int, default=10)
    searching.set_defaults(run=_search)

    pack = commands.add_parser(
        "pack",
        parents=[data],
        help="show chosen messages as context, and save them as a pack with --save",
    )
    pack.add_argument("references", nargs="+", metavar="ID:MESSAGES", help="such as 3fa1b2c4:3,5-7")
    pack.add_argument("--title", help="default: the title of the first conversation")
    pack.add_argument("--space", default=DEFAULT_SPACE, help=f"default: {DEFAULT_SPACE}")
    pack.add_argument("--add-to", metavar="PACK", help="add to this pack, as a new revision")
    pack.add_argument("--save", action="store_true", help="without it, nothing is saved")
    pack.set_defaults(run=_pack)

    delete = commands.add_parser("delete", parents=[data], help="delete stored conversations")
    delete.add_argument("conversations", nargs="*", metavar="ID")
    delete.add_argument("--all", action="store_true", help="every conversation")
    delete.set_defaults(run=_delete)
    return parser


def _import(options: argparse.Namespace) -> int:
    store = _store(options)
    failed = False
    for path in options.files:
        name = safe(path.name)
        try:
            report = store.import_file(path)
        except PackError as error:
            sys.stderr.write(f"{name}: {error.code.value}: {error.message} Nothing was imported.\n")
            failed = True
            continue
        say(f"{name}: {_told(report)}")
        for item in report.refused[:_SHOWN]:
            sys.stderr.write(f"Not imported: {item.place}: {item.reason}.\n")
        if len(report.refused) > _SHOWN:
            sys.stderr.write(f"Not imported: {len(report.refused) - _SHOWN} more.\n")
    return 1 if failed else 0


def _told(report: ImportReport) -> str:
    counts = [f"{report.added} added", f"{report.updated} updated", f"{report.unchanged} unchanged"]
    if report.older:
        counts.append(f"{report.older} older than the stored version, not used")
    if report.refused:
        counts.append(f"{len(report.refused)} refused")
    text = f"{', '.join(counts)}. {report.messages} messages saved."
    if not (report.added or report.updated or report.unchanged or report.older or report.refused):
        text = "the file has no conversations."
    if report.skipped:
        text += f"\n  Left out: {_listed(report.skipped)}."
    return text


def _list(options: argparse.Namespace) -> int:
    found = _store(options).summaries(options.platform)
    if options.json:
        say_json([asdict(item) for item in found])
        return 0
    for item in found:
        say(_line(item))
    if not found:
        say("There are no conversations. Import an export with: tokenless chats import FILE")
    return 0


def _show(options: argparse.Namespace) -> int:
    store = _store(options)
    summary, messages = store.load(store.find(options.conversation))
    if not options.branches:
        messages = [message for message in messages if message.main]
    if options.json:
        say_json({**asdict(summary), "messages": [asdict(message) for message in messages]})
        return 0
    say(f"{summary.title}\n{summary.id}, {summary.platform}, from {summary.file}")
    for message in messages:
        say(f"\n{_heading(message)}\n{_body(message)}")
    if summary.other_branches and not options.branches:
        say(f"\n{summary.other_branches} messages are on other branches. See --branches.")
    if summary.skipped:
        say(f"\nLeft out of the import: {_listed(summary.skipped)}.")
    return 0


def _search(options: argparse.Namespace) -> int:
    store = _store(options)
    where = Filter(
        platform=options.platform,
        role=options.role,
        conversation=store.find(options.conversation) if options.conversation else None,
        since=options.since,
        until=options.until,
    )
    found = search(store, options.question, where, options.limit)
    if options.json:
        say_json(
            {
                "titles": [asdict(item) for item in found.titles],
                "messages": [_hit_dict(hit) for hit in found.messages],
            }
        )
    else:
        if found.titles:
            say("Conversations with a matching title:")
            for item in found.titles:
                say(f"  {_line(item)}")
            say("")
        for hit in found.messages:
            say(f"{hit.reference}  {hit.conversation.title}")
            say(f"  {hit.conversation.platform}, {_about(hit.message)}")
            say("  > " + hit.excerpt.replace("\n", "\n  > ") + "\n")
        if found.messages:
            say(f"Take messages into a pack: tokenless chats pack {found.messages[0].reference}")
    for phrase in found.missing_phrases:
        sys.stderr.write(f'No message has exactly "{safe(phrase)}".\n')
    if not found.messages and not found.titles:
        sys.stderr.write("Nothing was found.\n")
        return _NOTHING_FOUND
    return 0


def _pack(options: argparse.Namespace) -> int:
    store = _store(options)
    packs = PackStore(options.data_dir / PACKS_FILE) if options.save or options.add_to else None
    chosen = [_chosen(store, reference) for reference in options.references]
    base = packs.load(packs.find(options.add_to)) if packs and options.add_to else None
    if base is not None and options.title:
        raise invalid("--title is for a new pack.")
    builder = PackBuilder(options.title or chosen[0][0].title, base=base)
    for summary, messages in chosen:
        add_messages(builder, summary, messages)
    pack = builder.build()
    if base is not None and pack.evidence == base.evidence:
        raise invalid("These messages are in the pack already.")
    context = render_pack(pack, EstimatedCounter(), TokenBudget(2**40))
    say(context.text)
    sys.stderr.write(f"{context.tokens} tokens ({context.count_type})\n")
    for caution in cautions(pack, context.left_out, context.text):
        sys.stderr.write(f"Warning: {safe(str(caution))}\n")
    if packs is None or not options.save:
        sys.stderr.write("This is a preview. Nothing was saved. Save it with --save.\n")
        return 0
    if base is not None:
        packs.update(pack)
    else:
        packs.create(pack, options.space)
    say(f"\nSaved {pack.id}, revision {pack.revision}")
    say(f"Text within a budget: tokenless pack render {pack.id[:8]} --budget 4000")
    return 0


def _delete(options: argparse.Namespace) -> int:
    if options.all == bool(options.conversations):
        raise invalid("Name the conversations, or use --all.")
    store = _store(options)
    names = (
        [item.id for item in store.summaries()]
        if options.all
        else list(dict.fromkeys(store.find(name) for name in options.conversations))
    )
    store.delete(names)
    say(f"Deleted {len(names)} conversations. Packs with quotes and your export files remain.")
    return 0


# --- Parts ---


def _store(options: argparse.Namespace) -> ConversationStore:
    return ConversationStore(options.data_dir / FILE_NAME)


def _chosen(store: ConversationStore, reference: str) -> tuple[ConversationSummary, list[Message]]:
    match = _REFERENCE.fullmatch(reference)
    if not match:
        raise invalid("Choose messages like this: 3fa1b2c4:3,5-7")
    summary, messages = store.load(store.find(match[1]))
    known = {message.number: message for message in messages}
    numbers: dict[int, None] = {}
    for part in match[2].split(","):
        first, _, last = part.partition("-")
        end = int(last or first)
        if not 1 <= int(first) <= end <= len(messages):
            raise PackError(
                PackErrorCode.CONVERSATION_NOT_FOUND,
                f"The conversation has messages 1 to {len(messages)}.",
            )
        numbers.update(dict.fromkeys(range(int(first), end + 1)))
    return summary, [known[number] for number in sorted(numbers)]


def _line(item: ConversationSummary) -> str:
    day = (item.updated_at or item.created_at or "no date")[:10]
    return f"{item.id[:8]}  {day:10}  {item.platform:7}  {item.messages:5} messages  {item.title}"


def _about(message: Message) -> str:
    parts = [_NAMES[message.role], (message.created_at or "").replace("T", " "), message.model]
    if not message.main:
        parts.append("on another branch")
    return ", ".join(part for part in parts if part)


def _heading(message: Message) -> str:
    follows = "" if message.main else f" (follows {message.parent or 'nothing'})"
    return f"[{message.number}] {_about(message)}{follows}"


def _body(message: Message) -> str:
    return "\n\n".join(_part(part) for part in message.parts)


def _part(part: Part) -> str:
    if part.type == OMITTED:
        return f"[not imported: {part.label}]"
    if part.type == FILE:
        return f"[file: {part.label}]\n{part.text}"
    if part.type == CODE:
        return f"[code{f': {part.label}' if part.label else ''}]\n{part.text}"
    return part.text


def _hit_dict(hit: MessageHit) -> dict[str, object]:
    message = hit.message
    return {
        "reference": hit.reference,
        "conversation": hit.conversation.id,
        "title": hit.conversation.title,
        "platform": hit.conversation.platform,
        "message": message.number,
        "role": message.role,
        "created_at": message.created_at,
        "model": message.model,
        "main": message.main,
        "excerpt": hit.excerpt,
    }


def _listed(counts: dict[str, int]) -> str:
    return ", ".join(f"{count} {name}" for name, count in counts.items())


def _day(text: str) -> str:
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError("write the day as 2026-01-31") from None
