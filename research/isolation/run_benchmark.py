"""Cost of process isolation (from research/): `python -m isolation.run_benchmark`.

Compares the default parser in a worker process with the same parser in the calling process.
Results contain names of public documents, counts and times, never document text.
Run it on an otherwise idle computer.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import platform
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from tokenless_core import Document, Limits, ingest
from tokenless_core.intake import SourceFile
from tokenless_core.models import Page
from tokenless_core.parsers import IsolatedParser, Parser, PdfiumParser

REPO_ROOT = Path(__file__).resolve().parents[2]
# Not imported from `phase0`: every worker imports this module again, and must not load ReportLab.
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "phase0"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
CORPUS = REPO_ROOT / ".cache" / "corpus"
# A short paper, a scan (the most memory) and a long report with tables.
CORPUS_NAMES = (
    "arxiv-2405.05394v1",
    "nbs-jres-49-409-1952",
    "occ-annual-report-2023",
)
THREADS = (1, 2, 4, 8)
JOBS = 24
SLOW_MS = 1500  # slower documents are measured twice only

# Prints the peak memory of a fresh process that reads one file, in MiB.
_MEMORY = """
import resource, sys
from pathlib import Path
from tokenless_core import ingest
from tokenless_core.parsers import PdfiumParser
before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
parser = PdfiumParser() if sys.argv[2] == "in_process" else None
ingest(Path(sys.argv[1]), parser=parser)
unit = 1024 ** 2 if sys.platform == "darwin" else 1024
print(round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / unit))
"""


class EmptyParser:
    """Does nothing, so that only the cost of the worker process is left."""

    parser_id = "empty"

    def parse(self, source: SourceFile, limits: Limits) -> Document:
        page = Page(1, 1.0, 1.0, "", (), has_text=False, has_images=False)
        return Document(source.content_hash, source.size_bytes, self.parser_id, (page,))


class MeasuredParser:
    """The default parser; writes the peak memory of its process to a file."""

    def __init__(self, target: Path) -> None:
        self._target = target

    @property
    def parser_id(self) -> str:
        return PdfiumParser().parser_id

    def parse(self, source: SourceFile, limits: Limits) -> Document:
        import resource  # Unix only

        document = PdfiumParser().parse(source, limits)
        self._target.write_text(str(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        return document


def milliseconds(action: Callable[[], object], repeats: int) -> dict[str, float]:
    times = []
    for _ in range(repeats):
        started = time.perf_counter()
        action()
        times.append(1000 * (time.perf_counter() - started))
    return {
        "median": round(statistics.median(times), 1),
        "min": round(min(times), 1),
        "max": round(max(times), 1),
        "repeats": repeats,
    }


def worker_memory(path: Path) -> int:
    with TemporaryDirectory() as folder:
        target = Path(folder) / "peak"
        ingest(path, parser=IsolatedParser(partial(MeasuredParser, target)))
        return round(int(target.read_text()) / (1024**2 if sys.platform == "darwin" else 1024))


def caller_memory(path: Path, mode: str) -> int:
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [sys.executable, "-c", _MEMORY, str(path), mode], capture_output=True, text=True, check=True
    )
    return int(done.stdout)


def throughput(paths: list[Path], threads: int, parser: Parser | None) -> float:
    jobs = [paths[index % len(paths)] for index in range(JOBS)]
    started = time.perf_counter()
    with ThreadPoolExecutor(threads) as pool:
        list(pool.map(lambda path: ingest(path, parser=parser), jobs))
    return round(JOBS / (time.perf_counter() - started), 2)


def measure_time(path: Path, repeats: int) -> dict[str, Any]:
    started = time.perf_counter()
    document = ingest(path)
    first = 1000 * (time.perf_counter() - started)
    if document != ingest(path, parser=PdfiumParser()):
        raise SystemExit(f"{path.name}: the results differ")
    if first > SLOW_MS:
        repeats = 2
    return {
        "pages": len(document.pages),
        "in_process_ms": milliseconds(lambda: ingest(path, parser=PdfiumParser()), repeats),
        "isolated_ms": milliseconds(lambda: ingest(path), repeats),
    }


def measure_memory(path: Path) -> dict[str, int]:
    return {
        "in_process_caller": caller_memory(path, "in_process"),
        "isolated_caller": caller_memory(path, "isolated"),
        "isolated_worker": worker_memory(path),
    }


def render(report: dict[str, Any]) -> str:
    env, start = report["environment"], report["worker_start_ms"]
    lines = [
        "# Cost of process isolation",
        "",
        "Generated by `research/isolation/run_benchmark.py`. Do not edit by hand.",
        "",
        f"- Date: {report['created_at']}",
        f"- Parser: `{report['parser']}`",
        f"- Machine: {env['platform']}, {env['cpus']} CPUs, Python {env['python']}",
        "- Every isolated result was identical to the in-process result.",
        "",
        "## Worker start",
        "",
        f"A worker that parses nothing takes {start['median']} ms (median of {start['repeats']}; "
        f"{start['min']} to {start['max']}).",
        "",
        "## Latency and peak memory",
        "",
        "Median time. Memory is the peak of each process, including Python itself.",
        "",
        "| Document | Pages | In process ms | Isolated ms | Added ms | Caller MiB, in process "
        "| Caller MiB, isolated | Worker MiB |",
        "|---|" + "--:|" * 7,
    ]
    for name, item in report["documents"].items():
        plain, isolated = item["in_process_ms"]["median"], item["isolated_ms"]["median"]
        memory = item["memory_mib"]
        cells = [name, item["pages"], plain, isolated, round(isolated - plain, 1), *memory.values()]
        lines.append("| " + " | ".join(map(str, cells)) + " |")
    lines += [
        "",
        "## Throughput",
        "",
        f"{JOBS} jobs over the {report['throughput']['documents']} test fixtures. PDFium is not "
        "thread-safe, so parsing in the calling process is always one at a time.",
        "",
        "| Mode | Documents per second |",
        "|---|--:|",
        f"| In process | {report['throughput']['in_process']} |",
    ]
    for threads, value in report["throughput"]["isolated"].items():
        lines.append(f"| Isolated, {threads} at a time | {value} |")
    return "\n".join([*lines, ""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    fixtures = sorted(FIXTURE_DIR.glob("*.pdf"))
    corpus = [path for name in CORPUS_NAMES if (path := CORPUS / f"{name}.pdf").is_file()]

    ingest(fixtures[0], parser=PdfiumParser())  # load the libraries, which is not measured
    empty = IsolatedParser(EmptyParser, "empty")
    paths = [*fixtures, *corpus]
    documents = {path.stem: measure_time(path, args.repeats) for path in paths}
    with ThreadPoolExecutor(4) as pool:  # does not change the peak memory of a process
        for path, memory in zip(paths, pool.map(measure_memory, paths), strict=True):
            documents[path.stem]["memory_mib"] = memory
    report: dict[str, Any] = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "parser": PdfiumParser().parser_id,
        "environment": {
            "platform": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
            "cpus": os.cpu_count(),
        },
        "worker_start_ms": milliseconds(lambda: ingest(fixtures[0], parser=empty), 15),
        "documents": documents,
        "throughput": {
            "documents": len(fixtures),
            "in_process": throughput(fixtures, 1, PdfiumParser()),
            "isolated": {str(count): throughput(fixtures, count, None) for count in THREADS},
        },
    }
    if multiprocessing.active_children():
        raise SystemExit("A worker is still running")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "isolation.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    rendered = render(report)
    (args.out / "isolation.md").write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
