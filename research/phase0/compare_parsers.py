"""Run both parsers over the same documents (from research/):

    python -m phase0.compare_parsers [--corpus DIR]

Needs PyMuPDF: install requirements-comparison.lock.

Every parser and document pair runs in its own process, so memory and time are comparable.
`NAME.html` beside a corpus PDF is used as an independent reference text. Results contain
counts and hashes only, never document text.
"""

from __future__ import annotations

import argparse
import html
import json
import platform
import re
import resource
import statistics
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from phase0.fidelity import score
from phase0.fixtures import FIXTURE_DIR
from phase0.reference_check import words
from phase0.run_benchmark import REPO_ROOT, RESULTS_DIR, page_markdown
from pymupdf_reference import PyMuPDFParser
from tokenless_core import ingest, optimize
from tokenless_core.normalization.characters import clean_characters
from tokenless_core.parsers import Parser, PdfiumParser
from tokenless_core.serialization import raw_text, to_markdown
from tokenless_core.tokenizers import TiktokenCounter

PARSERS: dict[str, type[Parser]] = {"pymupdf": PyMuPDFParser, "pypdfium2": PdfiumParser}
_REPEATS = 3
_TAG = re.compile(r"<[^>]+>")


def _peak_mb() -> float:
    divisor = 1024 * 1024 if sys.platform == "darwin" else 1024
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / divisor


def measure(name: str, path: Path, tokenizer_dir: Path) -> dict[str, Any]:
    parser = PARSERS[name]()
    baseline = _peak_mb()
    timings = []
    for _ in range(_REPEATS):
        started = time.perf_counter()
        document = ingest(path, parser=parser)
        timings.append(time.perf_counter() - started)
    peak = _peak_mb()
    optimized = optimize(document)
    markdown = to_markdown(optimized)
    raw = raw_text(document)
    counter = TiktokenCounter("gpt-5", tokenizer_dir)
    result: dict[str, Any] = {
        "parser": document.parser,
        "sha256": document.content_hash,
        "pages": len(document.pages),
        "extract_ms": round(1000 * statistics.median(timings), 1),
        "peak_memory_mb": round(peak),
        "baseline_memory_mb": round(baseline),
        "raw_tokens": counter.count(raw),
        "markdown_tokens": counter.count(markdown),
        "pages_fallen_back": sum(page.fell_back for page in optimized.pages),
        "warnings": dict(Counter(w for page in optimized.pages for w in page.warnings)),
        "blocks": dict(Counter(block.type for page in optimized.pages for block in page.blocks)),
        # Used by the parent to compare parsers, then dropped.
        "page_characters": [
            dict(Counter("".join(clean_characters(page.raw_text).text.split())))
            for page in document.pages
        ],
        "page_words": [dict(words(text)) for text in page_markdown(optimized)],
    }
    truth_path = path.with_suffix(".truth.json")
    if truth_path.is_file():
        truth = json.loads(truth_path.read_text(encoding="utf-8"))["pages"]
        result["fidelity_raw"] = score(truth, [page.raw_text for page in document.pages])
        result["fidelity_markdown"] = score(truth, page_markdown(optimized))
    reference_path = path.with_suffix(".html")
    if reference_path.is_file():
        text = html.unescape(_TAG.sub(" ", reference_path.read_text(encoding="latin-1")))
        reference = words(text)
        for label, output in (("raw", raw), ("markdown", markdown)):
            found = (reference & words(output)).total()
            result[f"reference_recall_{label}"] = round(100 * found / reference.total(), 2)
    return result


def _agreement(first: list[dict[str, int]], second: list[dict[str, int]]) -> tuple[float, float]:
    """Overall and worst-page overlap (percent) of two per-page multisets."""
    shares, common, size = [], 0, 0
    for a, b in zip(map(Counter, first), map(Counter, second), strict=True):
        shared, larger = (a & b).total(), max(a.total(), b.total())
        shares.append(100 * shared / larger if larger else 100.0)
        common, size = common + shared, size + larger
    return round(100 * common / size, 2) if size else 100.0, round(min(shares), 2)


def compare(path: Path, tokenizer_dir: Path) -> dict[str, Any]:
    results = {}
    for name in PARSERS:
        command = [sys.executable, "-m", "phase0.compare_parsers", "--worker", name, str(path)]
        output = subprocess.run(  # noqa: S603 - runs this module with fixed arguments
            [*command, "--tokenizer-dir", str(tokenizer_dir)],
            check=True,
            capture_output=True,
            text=True,
            cwd=Path(__file__).resolve().parents[1],
        ).stdout
        results[name] = json.loads(output)
    a, b = results["pymupdf"], results["pypdfium2"]
    summary: dict[str, Any] = {}
    for key in ("characters", "words"):
        overall, worst = _agreement(a[f"page_{key}"], b[f"page_{key}"])
        summary[f"{key}_agreement"] = overall
        summary[f"{key}_agreement_worst_page"] = worst
        del a[f"page_{key}"], b[f"page_{key}"]
    return {**results, "agreement": summary}


def render(report: dict[str, Any]) -> str:
    documents = report["documents"]
    env = report["environment"]
    lines = [
        "# Parser comparison results",
        "",
        "Generated by `research/phase0/compare_parsers.py`. Do not edit by hand.",
        "",
        f"- Date: {report['created_at']}; {env['platform']}, Python {env['python']}",
        f"- Parsers: `{'`, `'.join(report['parsers'])}`",
        f"- Each cell is PyMuPDF / pypdfium2. Time is the median of {_REPEATS} runs; memory is "
        "the peak of a process that handles one document.",
        "- Token counts are local `o200k_base` counts of text, not provider usage.",
        "",
        "| Document | Pages | Raw tokens | Markdown tokens | Extract ms | Peak MB "
        "| Characters agree | Words agree | Worst page | Fallbacks |",
        "|---|" + "--:|" * 9,
    ]

    def pair(item: dict[str, Any], key: str) -> str:
        return f"{item['pymupdf'][key]} / {item['pypdfium2'][key]}"

    for name, item in documents.items():
        agreement = item["agreement"]
        cells = [name, item["pymupdf"]["pages"]]
        cells += [
            pair(item, key)
            for key in ("raw_tokens", "markdown_tokens", "extract_ms", "peak_memory_mb")
        ]
        cells += [f"{agreement['characters_agreement']}%", f"{agreement['words_agreement']}%"]
        cells += [f"{agreement['words_agreement_worst_page']}%", pair(item, "pages_fallen_back")]
        lines.append("| " + " | ".join(map(str, cells)) + " |")

    metrics = ("units_intact", "word_recall", "sequence", "facts_intact", "table_rows")
    for stage in ("raw", "markdown"):
        lines += ["", f"## Fidelity against ground truth: {stage}", ""]
        lines.append("| Fixture | " + " | ".join(metrics) + " |")
        lines.append("|---|" + "--:|" * len(metrics))
        for name, item in documents.items():
            if f"fidelity_{stage}" not in item["pymupdf"]:
                continue
            a, b = (item[parser][f"fidelity_{stage}"] for parser in PARSERS)
            cells = ["n/a" if a[m] is None else f"{a[m]} / {b[m]}" for m in metrics]
            lines.append(f"| {name} | " + " | ".join(cells) + " |")

    lines += ["", "## Word recall against an independent HTML version", ""]
    lines += ["| Document | Raw | Markdown |", "|---|--:|--:|"]
    for name, item in documents.items():
        if "reference_recall_raw" in item["pymupdf"]:
            recall = [pair(item, f"reference_recall_{stage}") for stage in ("raw", "markdown")]
            lines.append(f"| {name} | " + " | ".join(recall) + " |")
    lines += ["", "## Warnings and structure", ""]
    lines += ["| Document | Parser | Warnings (pages) | Blocks |", "|---|---|---|---|"]
    for name, item in documents.items():
        for parser in PARSERS:
            counts = [
                ", ".join(f"{k} {v}" for k, v in sorted(item[parser][key].items())) or "none"
                for key in ("warnings", "blocks")
            ]
            lines.append(f"| {name} | {parser} | " + " | ".join(counts) + " |")
    return "\n".join([*lines, ""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, help="directory of additional local PDFs")
    parser.add_argument("--tokenizer-dir", type=Path, default=REPO_ROOT / ".cache" / "tokenizers")
    parser.add_argument("--worker", nargs=2, metavar=("PARSER", "PDF"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(measure(args.worker[0], Path(args.worker[1]), args.tokenizer_dir)))
        return
    paths = sorted(FIXTURE_DIR.glob("*.pdf"))
    if args.corpus:
        paths += sorted(args.corpus.resolve().glob("*.pdf"))
    documents = {path.stem: compare(path, args.tokenizer_dir) for path in paths}
    report = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "parsers": [factory().parser_id for factory in PARSERS.values()],
        "environment": {
            "platform": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
        },
        "documents": documents,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    target = RESULTS_DIR / "parser_comparison"
    target.with_suffix(".json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    rendered = render(report)
    target.with_suffix(".md").write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
