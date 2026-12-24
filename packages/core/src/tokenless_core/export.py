"""Write the result of `tokenless optimize`, never over a PDF or without being asked to."""

from __future__ import annotations

import contextlib
import os
import tempfile
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.models import OptimizedDocument
from tokenless_core.reporting import TokenReport

REPORT_VERSION = 1


def check_targets(source: Path, targets: Sequence[Path], *, replace: bool) -> None:
    """Called before any work is done, so that a refusal costs nothing and changes nothing."""
    resolved = [target.resolve() for target in targets]
    if len({str(target).casefold() for target in resolved}) != len(resolved):
        raise _refused("The output and the report must be two different files.")
    for target in resolved:
        if target.suffix.lower() == ".pdf" or _same_file(source, target) or _is_pdf(target):
            raise _refused("A PDF is never overwritten. Choose another name for the output.")
        if target.is_dir() or not target.parent.is_dir():
            raise _refused("The folder of the output does not exist, or the output is a folder.")
        if target.exists() and not replace:
            raise _refused("The output already exists. Use --force to replace it.")


def write_text(path: Path, text: str) -> None:
    """A complete file or none: a failure leaves an existing file as it was."""
    path = path.resolve()  # a link stays a link
    partial = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            errors="replace",
            newline="\n",
            dir=path.parent,
            prefix=".tokenless-",
            delete=False,
        ) as handle:
            partial = Path(handle.name)
            handle.write(text)
        partial.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o666 & ~_umask())
        partial.replace(path)
    except OSError as error:
        raise _refused("The output could not be written. Check the free space.") from error
    finally:
        if partial is not None:
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)


def build_report(document: OptimizedDocument, tokens: TokenReport) -> dict[str, object]:
    """Contains document text in `transformations`: everything that was removed or inserted."""
    source = document.source
    return {
        "report_version": REPORT_VERSION,
        "source": {
            "sha256": source.content_hash,
            "size_bytes": source.size_bytes,
            "pages": len(source.pages),
            "pages_requiring_ocr": list(source.pages_requiring_ocr),
        },
        "parser": source.parser,
        "optimizer_version": document.optimizer_version,
        "config_fingerprint": document.config_fingerprint,
        "tokens": tokens.to_dict(),
        "warnings": [
            {"page": page.number, "codes": list(page.warnings)}
            for page in document.pages
            if page.warnings
        ],
        "transformation_counts": dict(
            sorted(Counter(item.type for item in document.transformations).items())
        ),
        "transformations": [
            {
                "type": item.type,
                "loss_class": item.loss_class.value,
                "page": item.page_number,
                "source_ids": list(item.source_ids),
                "removed": item.removed,
                "inserted": item.inserted,
            }
            for item in document.transformations
        ],
    }


def _same_file(first: Path, second: Path) -> bool:
    try:
        return first.samefile(second)
    except OSError:
        return False


def _is_pdf(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            return b"%PDF-" in handle.read(1024)
    except OSError:
        return False


def _umask() -> int:
    current = os.umask(0)
    os.umask(current)
    return current


def _refused(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.OUTPUT_REFUSED, message, stage="output")
