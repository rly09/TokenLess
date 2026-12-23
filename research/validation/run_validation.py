"""Validate both parsers on the real-document corpus (from research/):

    python -m validation.run_validation --set held-out

Applies the acceptance conditions of docs/PARSER_EVALUATION.md. Fetch the corpus first with
scripts/fetch_corpus.py. Results contain counts, hashes and single symbols, never text.

The pypdfium2 adapter was tuned on the `development` set. The `held-out` set was chosen by a
fixed rule after the adapter was frozen, so its first run is the fair test.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from itertools import pairwise
from pathlib import Path
from typing import Any

from phase0.compare_parsers import PARSERS
from phase0.reference_check import words
from phase0.run_benchmark import REPO_ROOT, page_markdown
from tokenless_core import ingest, optimize
from tokenless_core.serialization import raw_text, to_markdown
from tokenless_core.tokenizers import TiktokenCounter

HERE = Path(__file__).resolve().parent
MAX_RECALL_LOSS = 0.5  # percentage points, condition 1
_SKIPPED = re.compile(r"<(script|style|annotation|annotation-xml)\b.*?</\1>", re.DOTALL)
_MARKUP = re.compile(r"<[^>]+>")
_BODY = re.compile(r"<article\b.*</article>", re.DOTALL)
_WORD = re.compile(r"[a-z]+")


def reference_text(path: Path) -> str:
    source = path.read_text(encoding="utf-8", errors="replace")
    body = _BODY.search(source)
    return html.unescape(_MARKUP.sub(" ", _SKIPPED.sub(" ", body.group() if body else source)))


def symbols(text: str) -> Counter[str]:
    """Greek letters, operators, arrows and brackets, after compatibility folding."""
    folded = unicodedata.normalize("NFKC", text)
    return Counter(
        char
        for char in folded
        if ord(char) > 0x7F and (unicodedata.category(char) == "Sm" or _is_greek_or_bracket(char))
    )


def _is_greek_or_bracket(char: str) -> bool:
    return "\u0370" <= char <= "\u03ff" or char in "⟨⟩⌊⌋⌈⌉‖′∅ℓℏ⊥†‡"


def _letters(text: str) -> dict[str, int]:
    """Letters and digits of a page; independent of spacing, line breaks and order."""
    return dict(Counter(char for char in unicodedata.normalize("NFKC", text) if char.isalnum()))


def _bigrams(text: str) -> Counter[tuple[str, str]]:
    return Counter(pairwise(_WORD.findall(text.lower())))


def _recall(reference: Counter[Any], found: Counter[Any]) -> float | None:
    total = reference.total()
    return round(100 * (reference & found).total() / total, 2) if total else None


def measure(name: str, path: Path, tokenizer_dir: Path) -> dict[str, Any]:
    started = time.perf_counter()
    document = ingest(path, parser=PARSERS[name]())
    elapsed = time.perf_counter() - started
    result = optimize(document)
    markdown = to_markdown(result)
    raw = raw_text(document)
    pages = page_markdown(result)
    counter = TiktokenCounter("gpt-5", tokenizer_dir)
    output: dict[str, Any] = {
        "parser": document.parser,
        "sha256": document.content_hash,
        "pages": len(document.pages),
        "extract_seconds": round(elapsed, 2),
        "markdown_tokens": counter.count(markdown),
        "unknown_characters": raw.count("\ufffd"),
        "private_use_characters": sum("\ue000" <= char <= "\uf8ff" for char in raw),
        "visible_characters": sum(not char.isspace() for char in raw),
        "warnings": dict(Counter(w for page in document.pages for w in page.warnings)),
        "pages_fallen_back": [page.number for page in result.pages if page.fell_back],
        "pages_needing_ocr": [page.number for page in result.source.pages if page.requires_ocr],
        "pages_without_text": sum(not page.has_text for page in document.pages),
        "blocks": dict(Counter(block.type for page in result.pages for block in page.blocks)),
        "page_characters": [_letters(page.raw_text) for page in document.pages],
        "page_words": [dict(words(text)) for text in pages],
    }
    reference_path = path.with_suffix(".html")
    if reference_path.is_file():
        reference = reference_text(reference_path)
        wanted, found = symbols(reference), symbols(markdown)
        output["reference"] = {
            "word_recall": _recall(words(reference), words(markdown)),
            "bigram_recall": _recall(_bigrams(reference), _bigrams(markdown)),
            "symbol_recall": _recall(wanted, found),
            "symbols_in_reference": wanted.total(),
            "symbols_missing": dict((wanted - found).most_common(25)),
        }
    return output


def _merge(pages: Iterable[dict[str, int]]) -> Counter[str]:
    total: Counter[str] = Counter()
    for page in pages:
        total.update(page)
    return total


def compare(item: dict[str, Any], corpus: Path, tokenizer_dir: Path) -> dict[str, Any]:
    path = corpus / f"{item['name']}.pdf"
    if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
        raise SystemExit(f"{path.name} is not the recorded version")
    results: dict[str, Any] = {"group": item["group"]}
    for name in PARSERS:
        command = [sys.executable, "-m", "validation.run_validation", "--worker", name, str(path)]
        done = subprocess.run(  # noqa: S603 - runs this module with fixed arguments
            [*command, "--tokenizer-dir", str(tokenizer_dir)],
            check=True,
            capture_output=True,
            text=True,
            cwd=HERE.parent,
        )
        results[name] = json.loads(done.stdout)
    first, second = (results[name].pop("page_words") for name in PARSERS)
    old, new = (results[name].pop("page_characters") for name in PARSERS)
    pairs = [(Counter(a), Counter(b)) for a, b in zip(old, new, strict=True)]
    results["letters_only_in_pymupdf"] = sum((a - b).total() for a, b in pairs)
    results["letters_only_in_pypdfium2"] = sum((b - a).total() for a, b in pairs)
    results["words_of_pymupdf_kept"] = _recall(_merge(first), _merge(second))
    results["words_of_pypdfium2_kept"] = _recall(_merge(second), _merge(first))
    results["verdict"] = judge(results)
    return results


def _adapter_hash() -> str:
    """Identifies the adapter code, to show whether it changed between runs."""
    folder = REPO_ROOT / "packages/core/src/tokenless_core/parsers"
    digest = hashlib.sha256()
    for path in sorted(folder.glob("*.py")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def judge(item: dict[str, Any]) -> dict[str, Any]:
    """Conditions 1 and 3. Condition 2 needs a human review of the listed pages."""
    old, new = item["pymupdf"], item["pypdfium2"]
    if "reference" in new:
        loss = old["reference"]["word_recall"] - new["reference"]["word_recall"]
        basis = "reference"
    else:
        loss, basis = 100 - (item["words_of_pymupdf_kept"] or 100.0), "pymupdf"
    return {
        "recall_basis": basis,
        "recall_loss": round(loss, 2),
        "condition_1": loss <= MAX_RECALL_LOSS,
        "condition_3": not new["pages_fallen_back"],
        "pages_to_review": new["warnings"].get("UNMAPPED_CHARACTERS", 0),
    }


def render(report: dict[str, Any]) -> str:
    lines = [
        f"# Real-document validation results: {report['set']} set",
        "",
        "Generated by `research/validation/run_validation.py`. Do not edit by hand.",
        "",
        "Cells with a slash are PyMuPDF / pypdfium2. Recall loss is measured against the HTML "
        "version where one exists, otherwise against PyMuPDF's words. Letters missing counts "
        "letters and digits that the other parser found on the same page.",
        "",
        "| Document | Pages | Basis | Recall loss | Words kept | Letters missing "
        "| Unknown characters | Pages to review | OCR pages | Fallbacks | Conditions 1, 3 |",
        "|---|--:|---|--:|--:|--:|--:|--:|--:|--:|---|",
    ]
    for name, item in report["documents"].items():
        old, new, verdict = item["pymupdf"], item["pypdfium2"], item["verdict"]
        both = [
            f"{old['unknown_characters']} / {new['unknown_characters']}",
            verdict["pages_to_review"],
            f"{len(old['pages_needing_ocr'])} / {len(new['pages_needing_ocr'])}",
            f"{len(old['pages_fallen_back'])} / {len(new['pages_fallen_back'])}",
        ]
        passed = ["pass" if verdict[key] else "**FAIL**" for key in ("condition_1", "condition_3")]
        kept = item["words_of_pymupdf_kept"]
        cells = [name, new["pages"], verdict["recall_basis"], f"{verdict['recall_loss']:+.2f}"]
        cells += ["n/a" if kept is None else f"{kept}%"]
        missing = [item.get(f"letters_only_in_{name}", "-") for name in reversed(PARSERS)]
        cells += [" / ".join(map(str, missing)), *both, ", ".join(passed)]
        lines.append("| " + " | ".join(map(str, cells)) + " |")
    lines += ["", "## Against the HTML version (percent)", ""]
    lines += ["| Document | Words | Word pairs (order) | Maths symbols | Symbols |"]
    lines += ["|---|--:|--:|--:|--:|"]
    for name, item in report["documents"].items():
        if "reference" in item["pymupdf"]:
            a, b = item["pymupdf"]["reference"], item["pypdfium2"]["reference"]
            keys = ("word_recall", "bigram_recall", "symbol_recall")
            cells = [f"{a[key]} / {b[key]}" for key in keys]
            lines.append(f"| {name} | " + " | ".join(cells) + f" | {a['symbols_in_reference']} |")
    lines += ["", "## Structure, size and time", ""]
    lines += ["| Document | Markdown tokens | Seconds | Tables | Blocks |", "|---|--:|--:|--:|--:|"]
    for name, item in report["documents"].items():
        a, b = item["pymupdf"], item["pypdfium2"]
        cells = [f"{a[key]} / {b[key]}" for key in ("markdown_tokens", "extract_seconds")]
        cells.append(f"{a['blocks'].get('table', 0)} / {b['blocks'].get('table', 0)}")
        cells.append(f"{sum(a['blocks'].values())} / {sum(b['blocks'].values())}")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "Times are single runs with other work in parallel; use them as a rough guide.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=REPO_ROOT / ".cache" / "corpus")
    parser.add_argument("--tokenizer-dir", type=Path, default=REPO_ROOT / ".cache" / "tokenizers")
    parser.add_argument("--set", choices=("development", "held-out"), default="held-out")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--worker", nargs=2, metavar=("PARSER", "PDF"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(measure(args.worker[0], Path(args.worker[1]), args.tokenizer_dir)))
        return
    items = json.loads((HERE / "corpus.json").read_text(encoding="utf-8"))["documents"]
    items = [item for item in items if item["set"] == args.set]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = pool.map(lambda item: compare(item, args.corpus, args.tokenizer_dir), items)
        documents = {item["name"]: result for item, result in zip(items, results, strict=True)}
    report = {"set": args.set, "adapter_sha256": _adapter_hash(), "documents": documents}
    stem = f"results_{args.set.replace('-', '_')}"
    text = json.dumps(report, indent=1, ensure_ascii=False)
    (HERE / f"{stem}.json").write_text(text + "\n", encoding="utf-8")
    rendered = render(report)
    (HERE / f"{stem}.md").write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
