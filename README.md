<h1>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/logo-on-dark.svg">
  <img src="brand/logo-on-light.svg" alt="Pannier" width="260">
</picture>
</h1>

**Bring your project with you when you change AI tools.** Pannier keeps goals, decisions and sources on your computer, and carries them from one AI
tool to the next. Its engine prepares PDFs with less noise, keeps page references, and reports measured token counts.

Pannier was called TokenLess until December 2026. The repository, the Python packages (`tokenless-*`) and the data folder `~/.tokenless` still have that
name, and the old commands still work: ADR-037 in [docs/DECISIONS.md](docs/DECISIONS.md).

**Website:** [tokenless-eight.vercel.app](https://tokenless-eight.vercel.app)

**Status:** working local prototype: it indexes a PDF and selects the passages for a question within a
token budget, on the command line, as a local MCP server for AI clients, or in a desktop application.
It also carries the state of a task between AI tools in a context pack.
It can be installed as Python packages, which are not published yet. There is no public HTTP API. A browser extension
shows the stored packs, copies text and inserts it into ChatGPT, Claude, Gemini and Perplexity after a click. It is a prototype for macOS: [docs/BROWSER_EXTENSION.md](docs/BROWSER_EXTENSION.md).
Product overview: [docs/README.md](docs/README.md). Findings:
[docs/PHASE0_REPORT.md](docs/PHASE0_REPORT.md).

## Limits to know

- The CI tests pass on Linux, Windows and macOS. The real documents were checked on macOS arm64 only:
  [docs/PLATFORM_SUPPORT.md](docs/PLATFORM_SUPPORT.md).
- No company 10-K filing has been tested.
- Scanned pages are reported (`document.pages_requiring_ocr`), not read. There is no OCR yet.
- Characters that cannot be identified appear as `\ufffd`, with the warning `UNMAPPED_CHARACTERS`.

## Install

Requires Python 3.11 or newer. The packages are not on PyPI yet. Build them once, from the
repository root:

```bash
python3 -m pip wheel --no-deps -w dist packages/core packages/context packages/mcp
```

The files in `dist` are all that another computer needs. There, in a new virtual environment, install the command line and the MCP server
with search by meaning:

```bash
python -m pip install --find-links dist "tokenless-mcp[semantic]"
```

Then download the tokenizer and the search model. The command shows source, license, size and SHA-256 of each file and asks first. No
document data is sent, and it is the only command that uses the network:

```bash
pannier setup
```

```bash
pannier doctor
```

`doctor` checks the installation and says how to repair it. Without `setup`, keyword search works, and token counts are estimates (`--estimate`).

## Convert a PDF to Markdown

```bash
pannier optimize paper.pdf --out paper.md --report paper.json
```

The report has the token counts before and after, and every change with the text that was removed or inserted. The PDF is only read. An output that
exists is replaced only with `--force`, and a PDF never.

## Setup for development

Run from the repository root.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements-dev.lock
```

```bash
.venv/bin/python -m pip install --no-deps -e packages/core -e packages/context -e packages/mcp -e packages/desktop
```

The tests need the public 3.6 MB vocabulary file. This saves it in `.cache`:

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

To build the packages and use them in a new environment outside the checkout, as CI does on Linux, Windows and macOS:

```bash
.venv/bin/python -m pip wheel --no-deps -w dist packages/core packages/context packages/mcp packages/desktop
```

```bash
.venv/bin/python scripts/clean_install_test.py dist --model --desktop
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
.venv/bin/pannier-desktop
```

A library, reader, search and evidence workspace for your PDFs. Everything stays on this computer. It quotes passages with their
pages; it writes no answers, because no language model is included. The interface was tested on macOS only, the service behind
it also on Linux and Windows. Window, options, data and
limits: [docs/DESKTOP_APP.md](docs/DESKTOP_APP.md).

## Ask a question about a PDF

```bash
pannier ask paper.pdf "What was the sample size?" --budget 2000
```

It prints the selected passages with page marks, the token counts of the document and the prompt, and what
was left out. The PDF is parsed only once. The index in `~/.tokenless` contains its text; `pannier delete`
removes it. No question or document leaves the computer, and no AI model is called.

`--method hybrid` also searches by meaning. It needs the extra `semantic` and the model of 134 MB from `pannier setup`.

How it works: [docs/CONTEXT_ENGINE.md](docs/CONTEXT_ENGINE.md). How well:
[docs/RETRIEVAL_EVALUATION.md](docs/RETRIEVAL_EVALUATION.md). Whether a model answers equally well from the shorter
context is not measured yet: [docs/ANSWER_QUALITY_EVALUATION.md](docs/ANSWER_QUALITY_EVALUATION.md).

## Use it from an AI client (MCP)

With the environment of the installation active:

```bash
claude mcp add pannier -- "$(command -v pannier-mcp)" --allow "$HOME/Documents"
```

The client can then read PDFs in the allowed folder, search them and fetch passages with page numbers within a
token budget. The server itself uses no network, API key or AI model. Other clients, tools and limits:
[docs/MCP_SERVER.md](docs/MCP_SERVER.md). Claude Code and Codex connect and call the tools; only Codex
has been tested with a real model, on one paper: [docs/MCP_PHASE_B_REPORT.md](docs/MCP_PHASE_B_REPORT.md).

## Take a task to another AI tool

A context pack holds goal, requirements, decisions, code and quotes with their pages. Make one from the answer of the AI that you are using, then paste the text into the
next one:

```bash
pannier pack form
```

```bash
pannier pack create --form reply.md
```

```bash
pannier pack render ID --budget 4000
```

Everything stays on this computer. Commands, format and limits: [docs/CONTEXT_PACKS.md](docs/CONTEXT_PACKS.md). How well a real model continues from a pack has not been
tested.

## Search your old AI conversations

Import the export file that ChatGPT or Claude gives you, search it on this computer, and take messages into a context pack:

```bash
pannier chats import export.zip
```

```bash
pannier chats search "why did we choose SQLite"
```

Pannier never reads the websites. Compatibility with real exports of ChatGPT and Claude is **not yet validated**; only made-up files were tested: [docs/CONVERSATIONS.md](docs/CONVERSATIONS.md).

## Website

The website, <https://tokenless-eight.vercel.app>, is in [apps/website](apps/website/README.md). It does not depend on the desktop application or the extension.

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

Public names, examples and the rules for changes: [docs/PYTHON_API.md](docs/PYTHON_API.md).

The PDF is parsed in a separate process with limits on time, memory, pages and text
([docs/CORE_ENGINE.md](docs/CORE_ENGINE.md), section 7). That process is not a sandbox:
[docs/SECURITY_PRIVACY.md](docs/SECURITY_PRIVACY.md), section 12.

## License

Pannier is under the [MIT license](LICENSE). Its dependencies are permissive, except certifi (MPL-2.0). Each package has their
notices in `THIRD_PARTY_NOTICES.txt`, for example [those of the core](packages/core/THIRD_PARTY_NOTICES.txt). PyMuPDF (AGPL-3.0 or commercial)
is used for development comparisons only and must not be distributed. See ADR-008 in
[docs/DECISIONS.md](docs/DECISIONS.md) and [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md).
