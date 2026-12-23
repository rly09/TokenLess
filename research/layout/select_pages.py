"""Draw the evaluation pages: two pages from every accepted paper, at random with a fixed seed.

Every page can be drawn, except empty ones. Pages are not replaced for being hard, easy or dull.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).parent
_SEED = 20261224
_PAGES_PER_PAPER = 2
_EMPTY = {("tseg-1081", 22)}


def main() -> None:
    documents = json.loads((HERE / "evaluation_corpus.json").read_text("utf-8"))["documents"]
    generator = random.Random(_SEED)  # noqa: S311 - repeatable, not secret
    for document in documents:
        if "excluded" in document:
            continue
        name = document["name"]
        pages = [n for n in range(1, document["pages"] + 1) if (name, n) not in _EMPTY]
        print(name, *sorted(generator.sample(pages, _PAGES_PER_PAPER)))


if __name__ == "__main__":
    main()
