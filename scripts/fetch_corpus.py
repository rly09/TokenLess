"""Download the real-document validation corpus listed in research/validation/corpus.json.

Files go to the git-ignored `.cache/corpus` and are never redistributed with the project. Each
file is checked against the recorded SHA-256; `--record` stores the hashes of new entries.
`--manifest` selects another list, such as the evaluation papers of the layout validation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = REPO_ROOT / "research" / "validation" / "corpus.json"
_MAX_BYTES = 100 * 1024 * 1024
_PAUSE_SECONDS = 3  # between requests to one host, unless its robots.txt asks for more
_HOST_PAUSE_SECONDS = {"arxiv.org": 15, "journals.plos.org": 30}


def _download(url: str, path: Path) -> None:
    headers = {"User-Agent": "document-corpus-check/1.0"}
    with requests.get(url, headers=headers, timeout=60, stream=True) as response:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_content(1 << 16):
            data += chunk
            if len(data) > _MAX_BYTES:
                raise ValueError(f"{url} is larger than the limit")
    path.write_bytes(data)


def _fetch_host(tasks: list[tuple[dict[str, Any], str, Path]], record: bool) -> list[str]:
    problems = []
    for item, key, path in tasks:
        url = item["url"] if key == "sha256" else item["reference_url"]
        try:
            if not path.is_file():
                _download(url, path)
                time.sleep(_HOST_PAUSE_SECONDS.get(urlsplit(url).netloc, _PAUSE_SECONDS))
        except (requests.RequestException, ValueError) as error:
            problems.append(f"{path.name}: {type(error).__name__}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if record and key not in item:
            item[key] = digest
        elif item.get(key) != digest:
            problems.append(f"{path.name}: content differs from the recorded version")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=REPO_ROOT / ".cache" / "corpus")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--record", action="store_true", help="store hashes of new entries")
    args = parser.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    hosts: dict[str, list[tuple[dict[str, Any], str, Path]]] = defaultdict(list)
    for item in manifest["documents"]:
        if "excluded" in item:
            continue
        hosts[urlsplit(item["url"]).netloc].append(
            (item, "sha256", args.dir / f"{item['name']}.pdf")
        )
        if "reference_url" in item:
            path = args.dir / f"{item['name']}.{item.get('reference_format', 'html')}"
            hosts[urlsplit(item["reference_url"]).netloc].append((item, "reference_sha256", path))
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = pool.map(lambda tasks: _fetch_host(tasks, args.record), hosts.values())
        problems = [problem for result in results for problem in result]
    if args.record:
        text = json.dumps(manifest, indent=1, ensure_ascii=False)
        args.manifest.write_text(text + "\n", encoding="utf-8")
    print(f"{len(manifest['documents'])} documents in {args.dir}")
    for problem in problems:
        print("PROBLEM", problem)
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
