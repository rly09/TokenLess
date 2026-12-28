"""The made-up workspace behind every picture and example on the website.

    .venv/bin/python apps/website/capture/world.py FOLDER

Writes PDFs, exports of conversations and context packs into FOLDER with the real TokenLess, and
the real output of its commands into src/data/demo.json. Nothing of the user is read: FOLDER is
the home folder and the data folder of every command.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from chat_exports import as_zip, chatgpt, chatgpt_message, claude, claude_message  # noqa: E402
from tokenless_context import (  # noqa: E402
    FILE_NAME,
    Code,
    Origin,
    PackBuilder,
    PackStore,
    Quote,
    render_selected,
)
from tokenless_context.conversations import (  # noqa: E402
    ConversationStore,
    add_messages,
    search,
)
from tokenless_core import EstimatedCounter, TokenBudget  # noqa: E402

USER = Origin("user", "command_line")
MODEL = Origin("model", "handoff_form", "chatgpt")
QUESTION = "why did we choose SQLite"
QUESTIONS = (QUESTION, "clocks differ", "team leaders")
BUDGETS = (300, 450, 700, 900)

PROTOCOL: list[tuple[str, list[str]]] = [
    (
        "1 Purpose",
        [
            "This document describes how a Fieldbook device and the server exchange records. A "
            "survey team can work a full day without a connection. When the connection returns, "
            "the device and the server must reach the same state without losing an edit.",
            "The protocol assumes that a connection can end at any time. Every step can be "
            "repeated, and repeating it changes nothing.",
        ],
    ),
    (
        "2 Terms",
        [
            "A record is one form that a surveyor has filled in. An edit is a change of one field "
            "in one record. The journal is the ordered list of edits on a device.",
            "An edit is confirmed when the server has stored it and has returned its number.",
        ],
    ),
    (
        "3 The journal",
        [
            "Each device numbers its edits with a counter of its own. The counter starts at 1 and "
            "never goes back. The time of the device is stored for display only, because clocks "
            "in the field have differed by up to eleven minutes.",
            "The journal is written before the screen confirms an edit. An edit leaves the journal "
            "only after the server has confirmed it.",
        ],
    ),
    (
        "4 Upload",
        [
            "The device sends its journal in the order of the counter, at most 500 edits in one "
            "request. The server stores all edits of a request or none of them.",
            "A device that was offline for more than 30 days must upload its complete journal "
            "before it downloads anything.",
        ],
    ),
    (
        "5 Merge",
        [
            "Two edits of different fields never conflict. The server keeps both.",
            "Two edits of the same field are a conflict if neither device had seen the other "
            "edit. The server keeps both values and marks the field. It never chooses one of them, "
            "and it never uses the time of a device to decide.",
            "A surveyor resolves a marked field on any device. The choice is an edit like any "
            "other.",
        ],
    ),
    (
        "6 Download",
        [
            "After the upload, the device asks for every edit after the last number that it knows. "
            "The answer is divided into pages of 1,000 edits.",
            "Deleted records are sent as an edit too, so that a device removes them.",
        ],
    ),
]
STORAGE: list[tuple[str, list[str]]] = [
    (
        "1 Scope",
        [
            "The requirements in this document apply to the storage of records on Android and on "
            "Windows tablets. They do not apply to the server.",
        ],
    ),
    (
        "2 Durability",
        [
            "A record that the screen shows as saved must survive a crash of the application and "
            "an empty battery. A crash during a write must not damage earlier records.",
            "The storage must recover without help from the surveyor.",
        ],
    ),
    (
        "3 Size and speed",
        [
            "A device holds up to 40,000 records and 6 GB of photographs. Opening a record takes "
            "at most 200 milliseconds on the slowest supported tablet.",
            "Photographs are stored as files. The record holds their name and their SHA-256.",
        ],
    ),
    (
        "4 Export",
        [
            "A team leader can copy all records of a device to a memory card without a connection. "
            "The copy is complete, or the export reports an error.",
        ],
    ),
]
TRIAL: list[tuple[str, list[str]]] = [
    (
        "1 Summary",
        [
            "Four teams used Fieldbook 0.8 for nine days. They recorded 3,116 forms, most of them "
            "without a connection. No form was lost. In 14 forms, two people had changed the same "
            "field before the devices were synchronised.",
        ],
    ),
    (
        "2 Conditions",
        [
            "The longest time without a connection was 52 hours. Temperatures fell to -11 degrees, "
            "and two tablets switched off while a form was being saved. Both opened the form "
            "without damage after the restart.",
        ],
    ),
    (
        "3 Findings",
        [
            "The clocks of the tablets differed by up to eleven minutes. In three of the 14 "
            "conflicts, the older edit had the later time.",
            "Surveyors expected to see which edits had not been uploaded yet. The number of "
            "waiting edits is now shown next to the name of the form.",
        ],
    ),
]


def write_pdf(
    path: Path,
    title: str,
    line: str,
    sections: list[tuple[str, list[str]]],
    breaks: tuple[int, ...],
) -> None:
    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=11.5, leading=14.5, spaceAfter=9)
    head = ParagraphStyle(
        "head", fontName="Helvetica-Bold", fontSize=13.5, leading=18, spaceBefore=16, spaceAfter=7
    )
    top = ParagraphStyle("top", fontName="Helvetica-Bold", fontSize=23, leading=28, spaceAfter=5)
    under = ParagraphStyle("under", fontName="Helvetica", fontSize=10.5, leading=15, spaceAfter=20)
    story: list[Any] = [Paragraph(title, top), Paragraph(line, under)]
    for number, (name, paragraphs) in enumerate(sections):
        if number in breaks:
            story.append(PageBreak())
        story.append(Paragraph(name, head))
        story.extend(Paragraph(text, body) for text in paragraphs)
        if name == "5 Merge":
            rows = [
                ["Edit A", "Edit B", "Result"],
                ["Field 1", "Field 2", "Both are kept"],
                ["Field 1", "Field 1, A was seen", "B replaces A"],
                ["Field 1", "Field 1, A was not seen", "Both values, field is marked"],
            ]
            style = TableStyle(
                [
                    ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 10),
                    ("FONT", (0, 1), (-1, -1), "Helvetica", 10),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.5, "#8c8c8c"),
                    ("LEFTPADDING", (0, 0), (0, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                ]
            )
            story.append(Table(rows, colWidths=[90, 160, 200], style=style, hAlign="LEFT"))
    document = SimpleDocTemplate(
        str(path), pagesize=A4, leftMargin=76, rightMargin=76, topMargin=72, bottomMargin=72,
        title=title, invariant=1,
    )  # fmt: skip
    document.build(story)


def moment(day: int, hour: int, minute: int = 0) -> float:
    return datetime(2026, 11, day, hour, minute, tzinfo=UTC).timestamp()


def chat(name: str, title: str, day: int, turns: list[str]) -> dict[str, Any]:
    """A conversation in the form of a ChatGPT export. The person starts, then they take turns."""
    nodes = []
    for number, text in enumerate(turns, 1):
        role = "user" if number % 2 else "assistant"
        parent = f"n{number - 1}" if number > 1 else "root"
        message = chatgpt_message(text, role, time=moment(day, 9, number * 3))
        nodes.append((f"n{number}", parent, message))
    made = chatgpt(name, title, nodes, f"n{len(turns)}")
    return {**made, "create_time": moment(day, 9), "update_time": moment(day, 10)}


def other_chat(name: str, title: str, day: int, turns: list[str]) -> dict[str, Any]:
    """The same in the form of a Claude export."""
    when = datetime.fromtimestamp(moment(day, 14), UTC).strftime("%Y-%m-%dT%H:%M:%S.000000Z")
    messages = [
        claude_message(
            f"{name}-{number}", text, "human" if number % 2 else "assistant", created_at=when
        )
        for number, text in enumerate(turns, 1)
    ]
    return claude(name, title, messages, created_at=when, updated_at=when)


def exports(folder: Path) -> list[Path]:
    storage = chat(
        "6f1c-storage",
        "Storage for the offline app",
        18,
        [
            "Fieldbook has to work a full day offline. Where do we keep the records on the tablet?",
            "Two candidates fit: one JSON file for each record, or one SQLite database.",
            "JSON files are easier to look at. What speaks against them?",
            "A crash during a write can leave half a file. You would need your own journal to "
            "repair it.",
            "The tablets do run out of battery in the field.",
            "Then choose SQLite. A transaction is complete or absent, so a crash during a write "
            "cannot damage earlier records. JSON can still be an export format.",
            "Agreed. SQLite for storage, JSON only for export.",
        ],
    )
    conflict = chat(
        "8a20-conflict",
        "Two people edit the same form",
        20,
        [
            "Two surveyors changed the same field offline. Can the later time win?",
            "Not safely. The clocks of your tablets differ, so the later time can belong to the "
            "older edit.",
        ],
    )
    release = other_chat(
        "2c77-release",
        "Release notes for Fieldbook 0.8",
        21,
        [
            "Write a short note about the move to SQLite for the team leaders.",
            "Records are now kept in one SQLite database on the tablet. Nothing changes in the "
            "way you export them.",
        ],
    )
    return [
        as_zip(folder / "chatgpt-export.zip", {"conversations.json": [storage, conflict]}),
        as_zip(folder / "claude-export.zip", {"conversations.json": [release]}),
    ]


CODE = """\
def merge(ours: Edit, theirs: Edit) -> Field:
    if theirs.seen(ours):
        return Field(theirs.value)
    if ours.seen(theirs):
        return Field(ours.value)
    return Field(ours.value, conflict=theirs.value)"""


def sync_pack(papers: Path, conversations: ConversationStore) -> PackBuilder:
    builder = PackBuilder("Offline sync for Fieldbook")
    file = (papers / "sync-protocol.pdf").read_bytes()
    protocol = builder.add_source(
        "document", "sync-protocol.pdf", sha256=hashlib.sha256(file).hexdigest(), pages=3
    )
    # `tokenless pack verify --pdf` finds both quotes on these pages: main() checks it.
    clocks = builder.add_evidence(
        protocol,
        [
            Quote(
                "The time of the device is stored for display only, because clocks in the field "
                "have differed by up to eleven minutes.",
                2,
            )
        ],
        ["3 The journal"],
    )
    builder.add_evidence(
        protocol,
        [
            Quote(
                "A device that was offline for more than 30 days must upload its complete journal "
                "before it downloads anything.",
                2,
            )
        ],
        ["4 Upload"],
    )
    hit = search(conversations, QUESTION).messages[0]
    [crash] = add_messages(builder, hit.conversation, [hit.message])
    builder.add_entry("goal", "A survey team can work a full day offline and lose no edit", USER)
    builder.add_entry("requirement", "Save every edit before the screen confirms it", USER)
    builder.add_entry("requirement", "Never overwrite an edit that the server has not seen", USER)
    old = builder.add_entry("decision", "Keep each record in a JSON file", MODEL)
    builder.add_entry(
        "decision",
        "Keep the records in SQLite, not in JSON files",
        USER,
        reason="A crash during a write must not damage earlier records",
        evidence=[crash],
        supersedes=[old],
    )
    builder.add_entry(
        "decision",
        "Order edits by a counter on each device, not by time",
        USER,
        reason="The clocks of the tablets differ",
        evidence=[clocks],
    )
    builder.add_entry("open_question", "How long does the server keep deleted records?", MODEL)
    builder.add_entry("next_step", "Test the merge with three devices", MODEL)
    builder.add_entry("code", CODE, MODEL, code=Code("python", "sync/merge.py"))
    return builder


def other_packs() -> list[tuple[PackBuilder, str]]:
    lease = PackBuilder("Report on the November trial")
    lease.add_entry("goal", "Tell the team leaders what changes before the next trial", USER)
    lease.add_entry("requirement", "At most two pages", USER)
    lease.add_entry("fact", "In 14 forms, two people had changed the same field", MODEL)
    export = PackBuilder("Export to a memory card")
    export.add_entry("goal", "Copy all records of a tablet without a connection", USER)
    export.add_entry("decision", "Write JSON for the export, not the SQLite file", USER)
    export.add_entry("open_question", "What happens when the card is full?", USER)
    return [(lease, "work"), (export, "default")]


def main(folder: Path) -> None:
    data = folder / "data"
    papers = folder / "papers"
    papers.mkdir(parents=True, exist_ok=True)
    write_pdf(
        papers / "sync-protocol.pdf",
        "Fieldbook sync protocol",
        "Draft 4, November 2026",
        PROTOCOL,
        (2, 4),
    )
    write_pdf(
        papers / "storage-requirements.pdf", "Storage requirements",
        "Fieldbook for tablets, version 1.2", STORAGE, (),
    )  # fmt: skip
    write_pdf(
        papers / "field-trial-november.pdf",
        "Field trial, November",
        "Nine days, four teams",
        TRIAL,
        (),
    )

    env = {**os.environ, "HOME": str(folder), "TOKENLESS_HOME": str(data), "COLUMNS": "92"}
    program = str(Path(sys.executable).parent / "tokenless")

    def run(*words: str) -> str:
        done = subprocess.run(  # noqa: S603 - our own program
            [program, *words], cwd=folder, env=env, text=True, capture_output=True, check=True
        )
        return (done.stdout + done.stderr).strip()

    imported = "\n".join(run("chats", "import", path.name) for path in exports(folder))
    found = run("chats", "search", QUESTION)
    listed = json.loads(run("chats", "search", QUESTION, "--json"))

    searches = [
        {"question": one, **json.loads(run("chats", "search", one, "--json"))} for one in QUESTIONS
    ]

    # The same steps by hand, in a data folder of their own.
    apart = ("--data-dir", "by-hand")
    run("chats", "import", "chatgpt-export.zip", *apart)
    reference = listed["messages"][0]["reference"]
    saved = run("chats", "pack", reference, "--save", "--title", "Offline sync", *apart)
    [made] = json.loads(run("pack", "list", "--json", *apart))
    short = made["id"][:8]
    decision = "Keep the records in SQLite, not in JSON files"
    added = run("pack", "add", short, "--decision", decision, *apart)
    quote = ("--pdf", "papers/sync-protocol.pdf", "--question", "device offline more than 30 days")
    quoted = run("pack", "add", short, *quote, "--evidence-budget", "420", *apart)
    rendered = run("pack", "render", short, "--budget", "4000", *apart)

    store = PackStore(data / FILE_NAME)
    for builder, space in other_packs():
        store.create(builder.build(datetime(2026, 11, 20, 9, tzinfo=UTC)), space)
    conversations = ConversationStore(data / "conversations.sqlite3")
    pack = sync_pack(papers, conversations).build(datetime(2026, 11, 24, 16, 30, tzinfo=UTC))
    store.create(pack)
    run("pack", "verify", pack.id, "--pdf", "papers/sync-protocol.pdf")
    chosen_entries = [entry.id for entry in pack.entries if entry.status == "active"]
    chosen_evidence = [item.id for item in pack.evidence]
    renders = []
    for budget in BUDGETS:
        result = render_selected(
            pack, EstimatedCounter(), TokenBudget(budget), chosen_entries, chosen_evidence
        )
        renders.append(
            {
                "budget": budget,
                "text": result.text,
                "tokens": result.tokens,
                "needed": result.budget_needed,
                "status": str(result.status),
                "left_out": [{"id": one.id, "kind": one.kind} for one in result.left_out],
            }
        )
    out = {
        "question": QUESTION,
        "import": imported,
        "search": found,
        "by_hand": {
            "id": short,
            "reference": reference,
            "save": saved,
            "add": added,
            "quote": quoted,
            "render": rendered,
        },
        "search_json": listed,
        "searches": searches,
        "pack_id": pack.id,
        "entries": [
            {"id": e.id, "kind": e.kind, "status": e.status, "text": e.text} for e in pack.entries
        ],
        "evidence": [
            {"id": e.id, "section": list(e.section), "text": e.quotes[0].text}
            for e in pack.evidence
        ],
        "renders": renders,
    }
    target = HERE.parent / "src" / "data" / "demo.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
