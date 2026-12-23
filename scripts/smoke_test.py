"""Check an installed tokenless-core that has only its production dependencies."""

from __future__ import annotations

from importlib.metadata import distributions, files
from pathlib import Path

from tokenless_core import ingest, optimize, to_markdown

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "phase0"


def main() -> None:
    installed = {item.metadata["Name"].lower() for item in distributions()}
    if "pymupdf" in installed:
        raise SystemExit("PyMuPDF must not be a production dependency (ADR-008)")
    if not any(item.name == "THIRD_PARTY_NOTICES.txt" for item in files("tokenless-core") or []):
        raise SystemExit("The package does not contain the third-party notices")
    document = ingest(FIXTURES / "mixed_scanned.pdf")
    if document.pages_requiring_ocr != (2,):
        raise SystemExit("The scanned page was not reported")
    if not to_markdown(optimize(document)).strip():
        raise SystemExit("No output")
    print(f"OK: {document.parser}, {len(document.pages)} pages")


if __name__ == "__main__":
    main()
