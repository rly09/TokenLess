# TokenLess

Local-first document optimization engine. It prepares PDFs for AI tools with less noise, keeps
page references, and reports measured token counts.

**Status:** working local prototype: it indexes a PDF and selects the passages for a question within a
token budget, on the command line, as a local MCP server for AI clients, or in a desktop application.
There is no installer, public HTTP API or browser extension yet.
Product overview: [docs/README.md](docs/README.md). Findings:
[docs/PHASE0_REPORT.md](docs/PHASE0_REPORT.md).

## Limits to know

- The CI tests pass on Linux, Windows and macOS. The real documents were checked on macOS arm64 only:
  [docs/PLATFORM_SUPPORT.md](docs/PLATFORM_SUPPORT.md).
- No company 10-K filing has been tested.
- Scanned pages are reported (`document.pages_requiring_ocr`), not read. There is no OCR yet.
- Characters that cannot be identified appear as `\ufffd`, with the warning `UNMAPPED_CHARACTERS`.

## Setup

Requires Python 3.11 or newer. Run from the repository root.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements-dev.lock
```

```bash
.venv/bin/python -m pip install --no-deps -e packages/core
```

Token counting needs a public 3.6 MB vocabulary file. This is the only step that downloads
anything at run time, and it sends no document data:

```bash
.venv/bin/python scripts/fetch_tokenizer.py
```

## Checks

```bash
.venv/bin/python -m pytest -q
```

```bash
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
```

The default installation does not include PyMuPDF, so its half of the parser comparison is
skipped. To run it too, read the license note in the file and install:

```bash
.venv/bin/python -m pip install -r requirements-comparison.lock
```

After an intended output change, regenerate the golden files and review the diff:

```bash
TOKENLESS_UPDATE_GOLDEN=1 .venv/bin/python -m pytest -q tests/integration -k golden
```

## Phase 0 benchmark

```bash
cd research && ../.venv/bin/python -m phase0.run_benchmark
```

Add `--corpus DIR` to measure your own PDFs. Results contain file names, hashes and counts, never
document text, but review them before committing.

To compare the two PDF parsers, install `requirements-comparison.lock` and run `python -m phase0.compare_parsers` the same way. See
[docs/PARSER_EVALUATION.md](docs/PARSER_EVALUATION.md).

To repeat the comparison on 54 real documents, run `scripts/fetch_corpus.py` (downloads about
200 MB), then `python -m validation.run_validation` from `research/`. See
[docs/PARSER_VALIDATION.md](docs/PARSER_VALIDATION.md).

To compare the page layout with an older version on real pages, see section 9 of
[LAYOUT_REPORT.md](docs/LAYOUT_REPORT.md).

To measure what the separate parser process costs, run `python -m isolation.run_benchmark` from
`research/`. Results: [isolation.md](research/isolation/results/isolation.md).

## Desktop application

```bash
.venv/bin/python -m pip install --no-deps -e packages/desktop
```

```bash
.venv/bin/tokenless-desktop
```

A library, reader, search and evidence workspace for your PDFs. Everything stays on this computer. It quotes passages with their
pages; it writes no answers, because no language model is included. The interface was tested on macOS only, the service behind
it also on Linux and Windows. Window, options, data and
limits: [docs/DESKTOP_APP.md](docs/DESKTOP_APP.md).

## Ask a question about a PDF

```bash
.venv/bin/python -m tokenless_core ask paper.pdf "What was the sample size?" --budget 2000 --data-dir .cache
```

It prints the selected passages with page marks, the token counts of the document and the prompt, and what
was left out. The PDF is parsed only once. The index in `--data-dir` contains its text; `tokenless delete`
removes it. No question or document leaves the computer, and no AI model is called.

`--method hybrid` also searches by meaning. It needs numpy and a model of about 130 MB:

```bash
.venv/bin/python scripts/fetch_embedding_model.py
```

How it works: [docs/CONTEXT_ENGINE.md](docs/CONTEXT_ENGINE.md). How well:
[docs/RETRIEVAL_EVALUATION.md](docs/RETRIEVAL_EVALUATION.md). Whether a model answers equally well from the shorter
context is not measured yet: [docs/ANSWER_QUALITY_EVALUATION.md](docs/ANSWER_QUALITY_EVALUATION.md).

## Use it from an AI client (MCP)

```bash
.venv/bin/python -m pip install --no-deps -e packages/mcp
```

```bash
claude mcp add tokenless -- "$PWD/.venv/bin/tokenless-mcp" --allow "$HOME/Documents"
```

The client can then read PDFs in the allowed folder, search them and fetch passages with page numbers within a
token budget. The server itself uses no network, API key or AI model. Other clients, tools and limits:
[docs/MCP_SERVER.md](docs/MCP_SERVER.md). Claude Code and Codex connect and call the tools; only Codex
has been tested with a real model, on one paper: [docs/MCP_PHASE_B_REPORT.md](docs/MCP_PHASE_B_REPORT.md).

## Using the engine

```python
from pathlib import Path
from tokenless_core import ingest, optimize, to_markdown

if __name__ == "__main__":  # required: the PDF is parsed in a new process
    document = ingest(Path("paper.pdf"))  # read-only
    result = optimize(document)
    print(to_markdown(result))
    print(result.transformations)  # audit trail; contains document text
```

The PDF is parsed in a separate process with limits on time, memory, pages and text
([docs/CORE_ENGINE.md](docs/CORE_ENGINE.md), section 7). That process is not a sandbox:
[docs/SECURITY_PRIVACY.md](docs/SECURITY_PRIVACY.md), section 12.

## License

No license has been chosen for TokenLess itself. Its PDF dependencies (pypdfium2 with PDFium, pypdf
and fontTools) are permissive, and their notices are in
[THIRD_PARTY_NOTICES.txt](packages/core/THIRD_PARTY_NOTICES.txt). PyMuPDF (AGPL-3.0 or commercial)
is used for development comparisons only and must not be distributed. See ADR-008 in
[docs/DECISIONS.md](docs/DECISIONS.md) and [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md).
