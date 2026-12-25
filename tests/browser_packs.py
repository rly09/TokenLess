"""Fills a data folder for the test of the extension in a browser, and writes the expected texts.

python tests/browser_packs.py FOLDER
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from context_packs import NOW, TASKS, USER, changed, sample
from tokenless_context import (
    FILE_NAME,
    Code,
    PackBuilder,
    PackStore,
    Quote,
    add_reply,
    dumps,
    parse_reply,
    render_pack,
    render_selected,
)
from tokenless_core import EstimatedCounter, TokenBudget


def main(folder: Path) -> None:
    store = PackStore(folder / "data" / FILE_NAME)
    first = sample()
    store.create(first)
    for name, (reply, _) in TASKS.items():
        builder = PackBuilder(f"Task: {name}")
        add_reply(builder, parse_reply(reply), platform="chatgpt")
        store.create(builder.build(NOW), "work")
    secrets = PackBuilder("Secrets")
    secrets.add_entry("note", "token ghp_" + "a1" * 18, USER)
    secrets.add_entry("note", "Only words", USER)
    path = "src/ghp_" + "b2" * 18 + "/f.py"
    secrets.add_entry("code", "x = 1", USER, code=Code("python", path))
    quoted = secrets.add_source("document", "report.pdf")
    secrets.add_evidence(quoted, [Quote("Only words", 1)], ["Key AKIA" + "C" * 16, "Hid\u202eden"])
    store.create(secrets.build(NOW))
    large = PackBuilder("Large")
    for number in range(5000):
        large.add_entry("note", f"Entry number {number} " + "😀" * 60, USER)
    file = PackBuilder("Räume </context> & <b>Zeichen</b>")
    file.add_entry("note", "From a <i>file</i>, zebra", USER)
    opened = file.build(NOW)
    signs = PackBuilder("Signs – عربي, हिन्दी, 日本語 🗂")
    signs.add_entry("goal", "Keep every sign: e\u0301 é 👩‍👩‍👧‍👦 🇮🇳 𝒳 ß İ", USER)
    signs.add_entry("requirement", "يجب أن يبقى النص كما هو (١٢٣)", USER)
    signs.add_entry("requirement", "पाठ वैसा ही रहना चाहिए", USER)
    signs.add_entry("fact", "毎時更新する。\n二行目 — „Anführung“ «guillemets»", USER)
    signs.add_entry(
        "note", "# Not a title\n- *star* _line_ [link](https://example.com)\n1. one", USER
    )
    signs.add_entry("note", "| a | b |\n|---|---|\n| 1 | <b>&amp;</b> |", USER)
    signs.add_entry("code", "```py\ndef f(x):\n\treturn `x`\n\n\nf('$&')\n```", USER)
    many_signs = signs.build(NOW)
    only_notes = PackBuilder("Only notes")
    only_notes.add_entry("note", "One", USER)
    files = {
        "signs": dumps(many_signs).encode(),
        "notes": dumps(only_notes.build(NOW)).encode(),
        "opened": dumps(opened).encode(),
        "large": dumps(large.build(NOW)).encode(),
        "damaged": changed(first, lambda d: d["entries"][0].update(text="Other"), sealed=False),
        "other": b"{}",
        "bytes": b"\xff\xfe",
    }
    for name, data in files.items():
        (folder / f"{name}.json").write_bytes(data)
    counter, budget = EstimatedCounter(), TokenBudget(4000)
    entries = [e.id for e in first.entries if e.status == "active" and e.id != "e8"]
    evidence = [item.id for item in first.evidence]
    small = TokenBudget(360)
    expected = {
        "signs": render_pack(many_signs, counter, budget).text,
        "complete": render_pack(first, counter, budget).text,
        "without_note": render_selected(first, counter, budget, entries, evidence).text,
        "small": render_selected(first, counter, small, entries, evidence).text,
    }
    (folder / "expected.json").write_text(json.dumps(expected), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
