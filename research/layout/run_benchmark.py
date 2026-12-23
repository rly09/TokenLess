"""Compare two versions of the engine on real documents (from research/):

    git archive 15bdda7 packages | tar -x -C /tmp/before
    python -m layout.run_benchmark --before /tmp/before/packages/core/src --set development

Scores both versions against pages read by eye (`layout_checks.json`), counts tokens, and measures
time and memory. For papers with an official HTML version it also measures how many sequences of
five words of the HTML appear in the output, which drops when columns are mixed. Fetch the corpus
first with scripts/fetch_corpus.py. Results contain names, counts and times, never document text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
AFTER = REPO_ROOT / "packages" / "core" / "src"
CORPUS = REPO_ROOT / ".cache" / "corpus"
TOKENIZER = "o200k_base"  # of gpt-4o
_WORD = re.compile(r"[a-z]+")
_GRAM = 5
# Time and memory: papers, a statistical release, a tax guide, a scan and an illustrated report.
TIMED = (
    "arxiv-2405.05394v1",
    "arxiv-2403.05602v1",
    "federal-register-2024-05191",
    "fed-z1-2024-03-07",
    "irs-p527",
    "nbs-jres-49-409-1952",
    "occ-annual-report-2023",
)
SLOW_MS = 5000  # slower documents are measured once
SCORES = {
    "order": "Reading order, neighbouring passages",
    "order_all_pairs": "Reading order, all pairs of passages",
    "joins": "Paragraphs continued across a column or float",
    "paragraphs": "Paragraphs in exactly one block",
    "footnotes_separate": "Footnotes in a block of their own",
    "footnotes_linked": "Footnotes linked to the right reference",
    "captions_separate": "Captions in a block of their own",
    "captions_linked": "Captions linked to the right figure or table",
    "false_captions": "Sentences wrongly taken for captions",
}


# --- one document, in a process that loads one version of the engine --------------------------


def work(source: Path, pdf: Path, *, score: bool) -> dict[str, Any]:
    sys.path.insert(0, str(source))
    import resource  # Unix only

    import tokenless_core
    from tokenless_core import ingest, optimize, to_markdown
    from tokenless_core.parsers import PdfiumParser

    if not Path(tokenless_core.__file__).is_relative_to(source):
        raise SystemExit("the wrong version of the engine was loaded")
    before = hashlib.sha256(pdf.read_bytes()).hexdigest()
    started = time.perf_counter()
    document = ingest(pdf, parser=PdfiumParser())
    parsed = time.perf_counter()
    result = optimize(document)
    optimized = time.perf_counter()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report: dict[str, Any] = {
        "pages": len(document.pages),
        "parse_ms": round(1000 * (parsed - started)),
        "optimize_ms": round(1000 * (optimized - parsed)),
        "peak_mib": round(peak / (1024**2 if sys.platform == "darwin" else 1024)),
    }
    if not score:
        return report
    from tokenless_core.tokenizers import TiktokenCounter

    markdown = to_markdown(result)
    counter = TiktokenCounter("gpt-4o", REPO_ROOT / ".cache" / "tokenizers")
    report |= {
        "tokens": counter.count(markdown),
        "fallback_pages": sum(page.fell_back for page in result.pages),
        "footnotes": sum(len(getattr(page, "footnotes", ())) for page in result.pages),
        "captions": sum(len(getattr(page, "captions", ())) for page in result.pages),
        "original_unchanged": hashlib.sha256(pdf.read_bytes()).hexdigest() == before,
        "html_recall": _recall(pdf.with_suffix(".html"), markdown),
        "checks": _checks(pdf, document, result),
    }
    return report


def _checks(pdf: Path, document: Any, result: Any) -> list[dict[str, Any]]:  # noqa: ANN401
    from layout.checks import score_page

    scores = []
    for truth in load_checks():
        if truth["name"] == pdf.stem:
            source = document.pages[truth["page"] - 1]
            page = result.pages[truth["page"] - 1]
            score = score_page(truth, page, (source.width, source.height))
            score["characters"] = _characters_kept(pdf, truth["page"], page)
            score["not_found"] = len(score["not_found"])  # a number: no text in the results
            scores.append(score)
    return scores


def _characters_kept(pdf: Path, number: int, page: Any) -> list[int] | None:  # noqa: ANN401
    """Letters and digits that another PDF library reads on the page, and how many we output.

    Needs PyMuPDF, a development-only dependency (ADR-008).
    """
    try:
        import pymupdf
    except ImportError:
        return None
    with pymupdf.open(pdf) as document:
        wanted = _letters(document[number - 1].get_text())
    found = _letters("".join(block.text for block in page.blocks))
    return [(wanted & found).total(), wanted.total()]


def _letters(text: str) -> Counter[str]:
    return Counter(char for char in unicodedata.normalize("NFKC", text) if char.isalnum())


def _recall(reference: Path, markdown: str) -> float | None:
    if not reference.is_file():
        return None
    from validation.run_validation import reference_text

    wanted = _grams(reference_text(reference))
    found = _grams(re.sub(r"<!--.*?-->", "", markdown))
    return round(100 * (wanted & found).total() / wanted.total(), 2)


def _grams(text: str) -> Counter[tuple[str, ...]]:
    words = _WORD.findall(text.lower())
    return Counter(zip(*(words[start:] for start in range(_GRAM)), strict=False))


# --- the comparison -------------------------------------------------------------------------


def load_checks() -> list[dict[str, Any]]:
    """All sets. Each evaluation set has its own file, so that nobody tunes on it by accident."""
    pages: list[dict[str, Any]] = []
    for name in ("layout_checks.json", "evaluation_checks.json", "papers_checks.json"):
        pages += json.loads((HERE / name).read_text("utf-8"))["pages"]
    return pages


def run(source: Path, pdf: Path, *, score: bool) -> dict[str, Any]:
    command = [sys.executable, "-m", "layout.run_benchmark", "--worker", str(source), str(pdf)]
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [*command, *(["--score"] if score else [])],
        capture_output=True,
        text=True,
        cwd=HERE.parent,
        check=False,
    )
    if done.returncode:
        raise SystemExit(f"{pdf.name}: {done.stderr[-2000:]}")
    report: dict[str, Any] = json.loads(done.stdout)
    return report


def totals(items: dict[str, dict[str, Any]], chosen: str) -> dict[str, Any]:
    sums: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    found = {"footnotes_found": 0, "captions_found": 0}
    characters = [0, 0]
    for item in items.values():
        for check in item["checks"]:
            if check["set"] != chosen:
                continue
            if check["characters"]:
                pair = zip(characters, check["characters"], strict=True)
                characters = [a + b for a, b in pair]
            for key in SCORES:
                sums[key] = [a + b for a, b in zip(sums[key], check[key], strict=True)]
            for key in found:
                found[key] += check[key]
    return {**sums, **found, "characters": characters}


def time_versions(sources: dict[str, Path], repeats: int) -> dict[str, Any]:
    """One at a time and in turns, so that both versions meet the same conditions."""
    report: dict[str, Any] = {}
    for name in TIMED:
        runs: dict[str, list[dict[str, Any]]] = {version: [] for version in sources}
        for number in range(repeats):
            if number and runs["before"][0]["parse_ms"] > SLOW_MS:
                break
            for version, source in sources.items():
                runs[version].append(run(source, CORPUS / f"{name}.pdf", score=False))
        report[name] = {
            version: {
                key: statistics.median(item[key] for item in items)
                for key in ("pages", "parse_ms", "optimize_ms", "peak_mib")
            }
            for version, items in runs.items()
        }
    return report


def code_hash(source: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted((source / "tokenless_core").rglob("*.py")):
        digest.update(path.relative_to(source).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:16]


def render(report: dict[str, Any]) -> str:
    before, after = report["scores"]["before"], report["scores"]["after"]
    documents = report["documents"]
    lines = [
        f"# Layout benchmark, {report['set']} pages",
        "",
        "Generated by `research/layout/run_benchmark.py`. Do not edit by hand.",
        "",
        f"- Date: {report['created_at']}",
        f"- Machine: {report['machine']}",
        f"- Code: before `{report['code']['before']}`, after `{report['code']['after']}`",
        f"- Pages read by eye: {report['checked_pages']}",
        f"- Documents optimized: {len(documents)}; pages that fell back to the raw text: "
        f"{_sum(documents, 'before', 'fallback_pages')} before, "
        f"{_sum(documents, 'after', 'fallback_pages')} after",
        "",
        "## Layout",
        "",
        "The old version has no links, so it scores zero there by construction.",
        "",
        "| Check | Before | After |",
        "|---|--:|--:|",
    ]
    for key, label in SCORES.items():
        lines.append(f"| {label} | {_share(before[key])} | {_share(after[key])} |")
    for kind in ("footnotes", "captions"):
        true = after[f"{kind}_separate"][1]
        lines.append(
            f"| {kind.capitalize()} reported ({true} exist) | - | {after[f'{kind}_found']} |"
        )
    if after["characters"][1]:
        kept = [100 * v["characters"][0] / v["characters"][1] for v in (before, after)]
        lines.append(
            f"| Letters and digits that PyMuPDF reads | {kept[0]:.2f} % | {kept[1]:.2f} % |"
        )
    old, new = _sum(documents, "before", "tokens"), _sum(documents, "after", "tokens")
    lines += [
        "",
        "## Tokens and word order, whole documents",
        "",
        f"`{TOKENIZER}` tokens of the Markdown output: {old:,} before, {new:,} after "
        f"({100 * (new - old) / old:+.2f} %).",
        "",
    ]
    recalls = [
        [item[version]["html_recall"] for item in documents.values()]
        for version in ("before", "after")
    ]
    if known := [pair for pair in zip(*recalls, strict=True) if None not in pair]:
        old_mean, new_mean = (statistics.mean(values) for values in zip(*known, strict=True))
        lines += [
            f"Sequences of {_GRAM} words of the official HTML found in the output, mean of "
            f"{len(known)} papers: {old_mean:.2f} % before, {new_mean:.2f} % after; "
            f"{sum(b > a for a, b in known)} papers higher, {sum(b < a for a, b in known)} lower.",
            "",
        ]
    if report["time"]:
        lines += [
            "## Time and memory",
            "",
            f"Median of {report['repeats']} fresh processes, parser in the same process. "
            "Before / after. Documents that take over 5 s to parse are measured once.",
            "",
            "| Document | Pages | Parse ms | Optimize ms | Total | Peak MiB |",
            "|---|" + "--:|" * 5,
        ]
        for name, item in report["time"].items():
            a, b = item["before"], item["after"]
            total = [v["parse_ms"] + v["optimize_ms"] for v in (a, b)]
            cells = [f"{a[k]:.0f} / {b[k]:.0f}" for k in ("parse_ms", "optimize_ms", "peak_mib")]
            change = f"{100 * (total[1] / total[0] - 1):+.0f} %"
            row = [name, f"{a['pages']:.0f}", cells[0], cells[1], change, cells[2]]
            lines.append("| " + " | ".join(row) + " |")
    return "\n".join([*lines, ""])


def _share(value: list[int]) -> str:
    return f"{value[0]} of {value[1]}"


def _sum(documents: dict[str, Any], version: str, key: str) -> int:
    return sum(item[version][key] for item in documents.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, help="source folder of the version to compare with")
    parser.add_argument(
        "--set", choices=("development", "held-out", "evaluation", "papers"), default="held-out"
    )
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--repeats", type=int, default=3, help="0 leaves out time and memory")
    parser.add_argument("--worker", nargs=2, metavar=("SOURCE", "PDF"), help=argparse.SUPPRESS)
    parser.add_argument("--score", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        source, pdf = (Path(value).resolve() for value in args.worker)
        print(json.dumps(work(source, pdf, score=args.score)))
        return
    if args.before is None:
        parser.error("--before is required")
    sources = {"before": args.before.resolve(), "after": AFTER}
    corpus = CORPUS / "evaluation" if args.set == "papers" else CORPUS
    checks = [check for check in load_checks() if check["set"] == args.set]
    names = sorted({check["name"] for check in checks})
    jobs = [(name, version) for name in names for version in sources]
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(
            pool.map(lambda j: run(sources[j[1]], corpus / f"{j[0]}.pdf", score=True), jobs)
        )
    documents: dict[str, dict[str, Any]] = defaultdict(dict)
    for (name, version), result in zip(jobs, results, strict=True):
        if not result["original_unchanged"]:
            raise SystemExit(f"{name}: the original file has changed")
        documents[name][version] = {
            key: value for key, value in result.items() if not key.endswith(("_ms", "_mib"))
        }
    report = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": f"{platform.platform()}, Python {platform.python_version()}",
        "set": args.set,
        "checked_pages": len(checks),
        "code": {version: code_hash(source) for version, source in sources.items()},
        "scores": {
            version: totals({name: item[version] for name, item in documents.items()}, args.set)
            for version in sources
        },
        "documents": documents,
        "repeats": args.repeats,
        "time": time_versions(sources, args.repeats) if args.repeats else {},
    }
    target = HERE / f"results_{args.set.replace('-', '_')}"
    target.with_suffix(".json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    target.with_suffix(".md").write_text(render(report), encoding="utf-8")
    print(f"Wrote {target}.md")


if __name__ == "__main__":
    main()
