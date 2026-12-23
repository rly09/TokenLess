"""Compare extraction with an independent text version of the same document.

Usage (from research/): python -m phase0.reference_check document.pdf document.html

Word recall is a multiset comparison. It cannot reach 100% when the two versions differ in
content, so compare the raw and Markdown rows with each other, not with 100%.
"""

from __future__ import annotations

import argparse
import html
import re
from collections import Counter
from pathlib import Path

from tokenless_core import ingest, optimize, raw_text, to_markdown

_WORD = re.compile(r"[a-z]+(?:-[a-z]+)*")
_TAG = re.compile(r"<[^>]+>")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("reference", type=Path, help="HTML or text")
    parser.add_argument("--encoding", default="latin-1")
    args = parser.parse_args()

    reference_text = args.reference.read_text(encoding=args.encoding)
    reference = words(html.unescape(_TAG.sub(" ", reference_text)))
    document = ingest(args.pdf)
    raw = words(raw_text(document))
    markdown = words(to_markdown(optimize(document)))
    total = reference.total()
    print(f"reference words:      {total}")
    print(f"raw word recall:      {100 * (reference & raw).total() / total:.2f}%")
    print(f"markdown word recall: {100 * (reference & markdown).total() / total:.2f}%")
    created = sorted(set(markdown) - set(raw) - set(reference))
    print(f"words in neither raw text nor reference: {len(created)}")


def words(text: str) -> Counter[str]:
    return Counter(_WORD.findall(text.lower()))


if __name__ == "__main__":
    main()
