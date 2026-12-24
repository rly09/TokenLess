"""For work on this repository: fetch a local embedding model into .cache.

Installed copies use `tokenless setup`, which this script shares its code with. It downloads public
model files at a fixed revision, verifies each SHA-256, and sends no document data.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tokenless_core.assets import DEFAULT_MODEL, model_asset
from tokenless_core.retrieval.embeddings import MODELS
from tokenless_setup.command import run

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=sorted(MODELS), default=DEFAULT_MODEL)
    parser.add_argument("--dir", type=Path, default=REPO_ROOT / ".cache" / "models")
    args = parser.parse_args()
    raise SystemExit(run([model_asset(args.model, args.dir)], agreed=True, dry_run=False))


if __name__ == "__main__":
    main()
