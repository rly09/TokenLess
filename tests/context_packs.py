"""Packs for tests."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from tokenless_context import Code, Origin, Pack, PackBuilder, Quote, digest, dumps

NOW = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
USER = Origin("user", "command_line")
MODEL = Origin("model", "handoff_form", "chatgpt")
CODE_TEXT = "def f(x):\r\n\treturn '```' + x  \n"


def sample() -> Pack:
    builder = PackBuilder("Pack store – Überblick 🗂")
    contract = builder.add_source("document", "contract.pdf", sha256="ab" * 32, pages=9)
    chat = builder.add_source("conversation", "Storage", platform="chatgpt")
    notice = builder.add_evidence(
        contract, [Quote("The notice period is 30 days.", 4, "p4-n2")], ["2 Terms"]
    )
    builder.add_evidence(chat, [Quote("Use SQLite,\nnot Postgres.")])
    builder.add_entry("goal", "Design the pack store", USER)
    builder.add_entry("requirement", "No field may be removed", USER, evidence=[notice])
    old = builder.add_entry("decision", "Use Postgres", MODEL)
    builder.add_entry("decision", "Use SQLite", MODEL, reason="It is local", supersedes=[old])
    builder.add_entry("next_step", "Write the migration test", MODEL)
    builder.add_entry("code", CODE_TEXT, MODEL, code=Code("python", "src/f.py", "abcdef1"))
    builder.add_entry("fact", "A parser may use 1 GiB", MODEL)
    builder.add_entry("note", "Lunch was good", USER)
    return builder.build(NOW)


def changed(pack: Pack, change: Callable[[dict[str, Any]], None], *, sealed: bool = True) -> bytes:
    """The file of a pack after a change by someone who also corrects the digest, or does not."""
    data = json.loads(dumps(pack))
    change(data)
    if sealed:
        data["digest"] = {"algorithm": "sha256", "value": digest(data)}
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


# Whole tasks. `kept` must reach the next tool word for word, whatever it is.
TASKS = {
    "code": (
        "# Rate limiter\n## Goal\n- Limit each user to 100 requests a minute\n"
        "## Requirements\n- Do not block the health check\n- Never log IP addresses\n"
        "## Decisions\n- Use a token bucket, not a fixed window\n  Reason: bursts at the edge\n"
        "## Open questions\n- What about admins?\n## Next steps\n1. Test with 2 clocks\n"
        "## Code\nFile: src/limit.py\n```python\nRATE = 100  # not 1000\n\tif x: pass\n```\n",
        ["Limit each user to 100 requests a minute", "Do not block the health check",
         "Never log IP addresses", "Use a token bucket, not a fixed window", "bursts at the edge",
         "What about admins?", "Test with 2 clocks", "RATE = 100  # not 1000\n\tif x: pass",
         "src/limit.py"],
    ),
    "contract": (
        "```markdown\n# Lease\n## Goal\n* End the lease by 31.03.2027\n## Requirements\n"
        "* Notice in writing, unless the landlord agrees otherwise\n## Facts\n"
        "* The deposit is 2.350,00 €\n## Risks\n* The heating costs are disputed\n```",
        ["End the lease by 31.03.2027", "Notice in writing, unless the landlord agrees otherwise",
         "The deposit is 2.350,00 €", "Risks", "The heating costs are disputed"],
    ),
    "other language": (
        "# 検索\n## Goal\n- 検索を速くする\n"
        "## Decisions\n- インデックスは毎晩ではなく毎時更新する\n",
        ["検索を速くする", "インデックスは毎晩ではなく毎時更新する"],
    ),
    "bug": (
        "# Crash on start\n## Goal\n- Find why version 2.4.1 crashes on Windows 11\n"
        "## Requirements\n- Do not change the public API\n- The fix must also work on 2.3\n"
        "## Facts\n- It fails only if the path has a space\n- 14 of 200 users are affected\n"
        "## Decisions\n- Do not catch the exception\n  Reason: it would hide the cause\n"
        "## Code\nFile: tests/test_path.py\n~~~python\nassert run('a b') == '```'\n~~~\n",
        ["Find why version 2.4.1 crashes on Windows 11", "Do not change the public API",
         "The fix must also work on 2.3", "It fails only if the path has a space",
         "14 of 200 users are affected", "Do not catch the exception",
         "it would hide the cause", "tests/test_path.py", "assert run('a b') == '```'"],
    ),
    "study": (
        "# Sleep study\n## Goal\n- Write the methods section\n## Requirements\n"
        "- Report p < 0.05 only with the effect size\n- At most 1,200 words, except the tables\n"
        "## Decisions\n- Exclude participants under 18, but not those over 65\n"
        "## Open questions\n- Is n = 48 enough?\n## Notes\n- 5 mg ± 0.2 mg per dose\n",
        ["Write the methods section", "Report p < 0.05 only with the effect size",
         "At most 1,200 words, except the tables", "Is n = 48 enough?",
         "Exclude participants under 18, but not those over 65", "5 mg ± 0.2 mg per dose"],
    ),
}  # fmt: skip
