# Desktop Application

A local PDF library, reader, search and evidence workspace. It is an adapter in `packages/desktop` around the core engine.
Reasons for the design: ADR-023 and ADR-024.

**Status:** works on macOS arm64. It installs as a Python package, which is not published. There is no installer. The service behind the interface passes its tests on Linux,
Windows and macOS with Python 3.11 and 3.15; the interface and the window have been used on macOS only (`PLATFORM_SUPPORT.md`).

## 1. Start

```bash
.venv/bin/python -m pip install --no-deps -e packages/desktop
```

```bash
.venv/bin/pannier-desktop
```

This opens the default browser. For a window of its own, install pywebview (BSD-3-Clause) once:

```bash
.venv/bin/python -m pip install "pywebview>=6.2.1,<7"
```

On Linux, pywebview also needs GTK or Qt with their own licenses (PyGObject is LGPL, PyQt is GPL or commercial). Pannier does not
name them as dependencies. Without them the browser opens.

Search by meaning is optional and needs numpy (extra `semantic`) and a model, a download of 134 MB that asks first:

```bash
.venv/bin/pannier setup --tokenizer none
```

| Option | Effect |
|---|---|
| `--data-dir DIR` | Another folder for the library and models. Default: `$TOKENLESS_HOME` or `~/.tokenless` |
| `--browser` | Use the default browser, not a window |
| `--no-window` | Only start the service and print its address |
| `--port N` | A fixed port. Default: a free one |
| `--keywords-only` | Do not prepare search by meaning |
| `--verbose` | Log events, without content |

## 2. What it does

- **Library:** documents with a picture of their first page, import by dialog or drag and drop, status and progress, collections, rename, retry, deletion. The same content
  is kept once. Interrupted work continues at the next start.
- **Reader:** continuous pages, page number, zoom, find, text selection, and marks on the passage that was opened.
- **Search:** keywords, meaning, or both, over the whole library, a collection or one document. Results have name, pages and excerpt.
- **Workspace:** a question gives numbered passages within 3,000 estimated tokens. They can be copied as a prompt. **No language
  model is included, so it quotes and does not answer.** With a connected model, the answer appears in its own labelled box above the evidence.

`Automatic` search uses keywords and meaning once every searched document is prepared for both, and keywords until then.
Relevance is relative to the best result of the same search. Search by meaning always finds a nearest passage, even if nothing fits.

## 3. Structure

```text
ui/          HTML, CSS and JavaScript modules. No build step, nothing loaded from elsewhere
web/         loopback service: access check, routes, server            (Starlette, uvicorn)
services/    library, jobs, corpus, search, workspace, answers, reader  (no web, no UI)
storage/     library database        rendering/   confined PDFium process, finding text on a page
tokenless_core                       parsing, index, retrieval, token budget: unchanged
```

Imports point downwards only, and tests enforce it. `application.py` joins the parts, `cli.py` starts them.

The core got one new module: `tokenless_core.isolation` makes the existing worker limits available to adapters. They use it through
`tokenless_core.integration` (`PYTHON_API.md`).

**Several documents:** the retrievers rank the passages of one document. `services/corpus.py` numbers the passages of all
documents in scope through and joins their term statistics, so the same retrievers rank them together. A test compares
the result with one large document.

**Marks:** the index keeps text and pages, not positions. `rendering/locate.py` finds a passage again by its letters and
digits. If a part is not found, the reader says so and marks only the rest. This happens mostly in tables.

**The HTTP routes are private to the interface** and may change at any time. They are not the API of `API_SPECIFICATION.md`.

## 4. Data and privacy

Everything is in `<data folder>/desktop`:

| | Content |
|---|---|
| `documents/` | A private copy of each PDF, so that citations stay correct if the original changes |
| `index.sqlite3` | Text, passages and vectors. Separate from the index of the command line and the MCP server |
| `library.sqlite3` | Names, collections, questions, evidence, answers, settings |
| `running.lock` | Empty. Locked while the application runs, so that a second one with the same folder does not start |

- Nothing is uploaded, and there is no telemetry. The interface may only connect to its own service (content security policy).
- **The files are not encrypted.** On Linux and macOS only the owner can read them.
- Deleting a document removes its copy, text, vectors, evidence, and every answer that used it. Database content is overwritten; a PDF
  copy is deleted, not overwritten. The question itself stays until its conversation is deleted. Originals are never touched.
- "Delete everything" also removes collections and conversations. The database files keep their size.
- Page images are kept in memory only, also the small ones in the library.
- Logs have codes and types of errors, never their text.

The service listens on 127.0.0.1 only. Every request needs the exact host name and a cookie that is given out for a random key at the start,
and requests from other pages are refused. Another program that runs as the same user is not kept out: it could read the files anyway.

**Repairs.** If the index of one document is damaged, it is built again, and searches leave that document out until then and
say so. If a stored copy is missing, adding the same PDF restores it. If preparing search by meaning fails, the document
stays searchable by keyword and the library offers "Retry". Without the model, automatic search uses keywords.

## 5. Connect a local model

Implement `AnswerProvider` in `services/answers.py` (`model_id` and `generate(prompt)`) and pass it to `build(..., answer_provider=...)`.
It must run on this computer without an account or key. If it fails, the evidence is still shown. Tested with a stand-in only, so
nothing is known about the quality of answers.

## 6. Tested

Automatic tests: `tests/unit/test_desktop_parts.py` and `tests/integration/test_desktop_app.py`. They use real PDFs, processes,
databases and HTTP, but no browser, so **the interface has no automatic tests**. They pass in CI on Linux, Windows and macOS with
Python 3.11 and 3.15 ([CI run](https://github.com/rly09/TokenLess/actions/runs/51575649535)). `scripts/smoke_test_desktop.py` checks the installed package there too.

By hand on macOS on 2026-12-24, before the new design of 2026-12-28 (ADR-037), with three public documents (29, 49 and 188 pages) and one locked file:

| Checked in a Chromium browser | |
|---|---|
| Import by drop, errors, progress, resuming after the process was killed | Works |
| Collections, selection of several documents, deletion, "Delete everything" | Works |
| Reader, zoom, find, selection, marks; both themes; 820 and 1,320 pixels wide | Works |
| Search, workspace, history, copying the prompt, answer box with a stand-in model | Works |

In the native window: library, page image, search and marks work.

Measured on the same computer:

| | |
|---|---|
| Indexing all three (266 pages, 814 passages) | about 10 s |
| Preparing search by meaning for them | about 3 minutes |
| A search over all three, index already loaded | 7 to 53 ms |
| Marks for 384 passages | all at least partly, 345 completely |

After the new design, every view was looked at in Chrome on macOS in both themes, at 640 and 1,280 pixels, with a made-up library: empty, library, selection, dialog, search,
reader, workspace and settings. The library, search and reader were also drawn once with the web view of macOS, without a window. The native window itself was not opened again.

**Not checked:** file dialog and drag and drop in the native window; screen readers; very large libraries (the corpus is
held in memory); the interface and window on Linux and Windows; an installer.

## 7. Limits

- Scanned pages are shown and counted, but cannot be searched. There is no OCR.
- Password-protected PDFs cannot be read.
- The rendering and parsing processes are limited, not sandboxed (`SECURITY_PRIVACY.md`, section 12).
