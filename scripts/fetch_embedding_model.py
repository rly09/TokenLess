"""Explicitly download a local embedding model for the optional semantic retrieval.

Downloads public model files at a fixed revision, verifies each SHA-256, and sends no document data.
The core package itself never downloads anything.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import requests

from tokenless_core.retrieval.embeddings import MODELS

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=sorted(MODELS), default="bge-small-en-v1.5")
    parser.add_argument("--dir", type=Path, default=REPO_ROOT / ".cache" / "models")
    args = parser.parse_args()

    spec = MODELS[args.model]
    folder = args.dir / spec.name
    folder.mkdir(parents=True, exist_ok=True)
    print(f"{spec.name}: {spec.repository} at {spec.revision}, license {spec.license}")
    for name, expected in spec.files.items():
        target = folder / name
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
            print(f"  {name}: already there")
            continue
        url = f"https://huggingface.co/{spec.repository}/resolve/{spec.revision}/{name}"
        response = requests.get(url, headers={"User-Agent": "model-fetch/1.0"}, timeout=300)
        response.raise_for_status()
        actual = hashlib.sha256(response.content).hexdigest()
        if actual != expected:
            raise SystemExit(f"{name}: checksum mismatch, not saved")
        target.write_bytes(response.content)
        print(f"  {name}: {len(response.content):,} bytes verified")


if __name__ == "__main__":
    main()
