"""Paired differences and indexing cost from a saved benchmark result.

cd research && ../.venv/bin/python -m retrieval.analyze test
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

from retrieval.metrics import interval

RESULTS = Path(__file__).with_name("results")
PAIRS = (
    ("hybrid:bge-small-en-v1.5", "bm25"),
    ("semantic:bge-small-en-v1.5", "bm25"),
    ("hybrid:all-MiniLM-L6-v2", "bm25"),
    ("hybrid:bge-small-en-v1.5", "hybrid:all-MiniLM-L6-v2"),
)


def main(name: str) -> None:
    rows = json.loads((RESULTS / f"{name}.json").read_text())["documents"]
    print("| Coverage difference | Budget | Mean [95 %] | Better | Worse |\n|---|---|---|---|---|")
    for first, second in PAIRS:
        for size in ("1000", "2000", "4000"):
            values: defaultdict[str, list[float]] = defaultdict(list)
            for row in rows:
                for q in row["questions"]:
                    if q["groups"]:
                        a, b = (
                            q["methods"][m]["budgets"][size]["coverage"] for m in (first, second)
                        )
                        values[row["document"]].append(a - b)
            flat = [v for vs in values.values() for v in vs]
            low, high = interval(values)
            better, worse = sum(v > 0 for v in flat), sum(v < 0 for v in flat)
            print(
                f"| {first} - {second} | {size} | {sum(flat) / len(flat):+.3f} "
                f"[{low:+.2f}, {high:+.2f}] | {better} | {worse} |"
            )
    print("\n| Document | Pages | Tokens | Chunks | Index MB |\n|---|---|---|---|---|")
    for row in rows:
        print(
            f"| {row['document']} | {row['pages']} | {row['document_tokens']:,} "
            f"| {row['chunks']} | {row['index_bytes'] / 1e6:.1f} |"
        )


if __name__ == "__main__":
    main(sys.argv[1])
