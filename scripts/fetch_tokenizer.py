"""For work on this repository: fetch the tokenizer vocabulary into .cache.

Installed copies use `tokenless setup`, which this script shares its code with. It downloads a
public vocabulary file, verifies its SHA-256, and sends no document data.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tokenless_core.assets import DEFAULT_TOKENIZER, tokenizer_asset
from tokenless_core.tokenizers.tiktoken_adapter import VOCABULARIES
from tokenless_setup.command import run

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encoding", choices=sorted(VOCABULARIES), default=DEFAULT_TOKENIZER)
    parser.add_argument("--dir", type=Path, default=REPO_ROOT / ".cache" / "tokenizers")
    args = parser.parse_args()
    raise SystemExit(run([tokenizer_asset(args.encoding, args.dir)], agreed=True, dry_run=False))


if __name__ == "__main__":
    main()
