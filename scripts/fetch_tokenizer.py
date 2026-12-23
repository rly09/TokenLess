"""Explicitly download the tokenizer vocabulary used for local token counts.

This script and `fetch_corpus.py` are the only ones that use the network. It downloads a
public vocabulary file, verifies its SHA-256, and sends no document data.
The core package itself never downloads anything.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from tokenless_core.tokenizers.tiktoken_adapter import VOCABULARIES

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encoding", choices=sorted(VOCABULARIES), default="o200k_base")
    parser.add_argument("--dir", type=Path, default=REPO_ROOT / ".cache" / "tokenizers")
    args = parser.parse_args()

    args.dir.mkdir(parents=True, exist_ok=True)
    os.environ["TIKTOKEN_CACHE_DIR"] = str(args.dir)
    from tiktoken.load import read_file_cached

    vocabulary = VOCABULARIES[args.encoding]
    data = read_file_cached(vocabulary.url, vocabulary.sha256)
    print(f"{args.encoding}: {len(data):,} bytes verified in {args.dir}")


if __name__ == "__main__":
    main()
