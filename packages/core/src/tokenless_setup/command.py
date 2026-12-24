"""`tokenless setup`: show what would be downloaded, ask, download and verify."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from tokenless_core.assets import Asset, AssetFile, AssetState
from tokenless_setup.download import download


def run(assets: Sequence[Asset], *, agreed: bool, dry_run: bool) -> int:
    """Returns 0 if everything is installed, or nothing had to be done in a dry run."""
    out = sys.stdout
    wanted: list[AssetFile] = []
    for asset in assets:
        missing = [file for file in asset.files if file.state() is not AssetState.INSTALLED]
        if not missing:
            out.write(f"{asset.name}: already installed and verified\n")
            continue
        out.write(f"{asset.name}: {asset.purpose}\n")
        out.write(f"  Source   {asset.source}\n  License  {asset.license}\n")
        for file in missing:
            out.write(f"  File     {file.name}, {_size(file.size_bytes)}\n")
            out.write(f"           {file.url}\n           SHA-256 {file.sha256}\n")
            out.write(f"           saved as {file.path}\n")
        wanted.extend(missing)
    if not wanted:
        return 0
    total = _size(sum(file.size_bytes for file in wanted))
    out.write(
        f"\nTotal: {total}. These servers will see your IP address, as with any download. "
        "No document, question or name is sent.\n"
    )
    if dry_run:
        out.write("Nothing was downloaded (--dry-run).\n")
        return 0
    if not agreed and not _agrees():
        out.write("Nothing was downloaded.\n")
        return 1
    for file in wanted:
        _fetch(file)
    out.write("Done. TokenLess now works without a network connection.\n")
    return 0


def _agrees() -> bool:
    if not sys.stdin.isatty():
        sys.stdout.write("No one can be asked here. Add --yes to agree to the download.\n")
        return False
    try:
        return input("Download now? [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def _fetch(file: AssetFile) -> None:
    shown = -1

    def progress(done: int) -> None:
        nonlocal shown
        percent = 100 * done // file.size_bytes
        if sys.stdout.isatty() and percent != shown:
            shown = percent
            sys.stdout.write(f"\r{file.name}: {percent} %")
            sys.stdout.flush()

    download(file, progress)
    start = "\r" if shown >= 0 else ""
    sys.stdout.write(f"{start}{file.name}: {_size(file.size_bytes)}, SHA-256 verified\n")


def _size(count: int) -> str:
    return f"{count / 1_000_000:.1f} MB" if count >= 100_000 else f"{count:,} bytes"
