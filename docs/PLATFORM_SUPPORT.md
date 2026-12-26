# Platform Support

A platform is supported only after the full test suite has passed on it. Wheels being available is not support.

There are two kinds of evidence here, and one does not replace the other:

- **Automated:** tests that CI repeats on every listed system. They use scripts as clients. No language model, AI application or chat website takes part.
- **By hand:** trials with real applications, on one computer (macOS arm64), once or a few times. They are in "Trials by hand".

## Automated tests

**Latest full run:** on 2026-12-24 all jobs passed on `main` at `8b94c67` ([CI run](https://github.com/rly09/TokenLess/actions/runs/51619037712)), with the engine, command line, context packs, MCP server,
desktop service and the clean installation:

| | Python | Passed | Skipped |
|---|---|--:|--:|
| Linux x64 and arm64 (Ubuntu) | 3.11 and 3.15 | 833 | 25 |
| macOS arm64 | 3.11 and 3.15 | 833 | 25 |
| Windows x64 | 3.11 and 3.15 | 825 | 33 |

`main` at `51d2da8` is newer by one fix and its 11 tests ([pull request 6](https://github.com/rly09/TokenLess/pull/6)). The same files passed the smaller set of jobs for pull requests
([CI run](https://github.com/rly09/TokenLess/actions/runs/51620024628)): Linux x64 and macOS with Python 3.11, Linux arm64 and Windows with Python 3.15. The run is marked as failed, because its last job, which only
stores a marker, did not start. **There is no full run for this commit.** On the developer computer (macOS arm64, Python 3.15) all 869 tests passed, none skipped.

An earlier full run had 665 tests passed and 25 skipped on Linux and macOS, and 658 and 32 on Windows (`5dca149`, without context packs, [CI run](https://github.com/rly09/TokenLess/actions/runs/51584934037)).

The skipped tests need PyMuPDF, the real documents, the embedding model or a second tokenizer file, or something that Windows does not have. The other jobs
check lint, formatting and types, and the built packages (see below). The table and numbers that follow are older.

| Platform | Wheels for all pinned dependencies | Tests |
|---|---|---|
| macOS arm64, Python 3.15 | Yes | **Passed** on 2026-12-23: the full suite locally, and the CI suite ([CI run](https://github.com/rly09/TokenLess/actions/runs/51280806817)) |
| macOS arm64, Python 3.11 | Yes | **CI suite passed** on 2026-12-23 (same run) |
| macOS arm64, Python 3.12 to 3.14 | Yes | Passed before the migration; not run again since |
| Linux x64 and arm64 (Ubuntu), Python 3.11 and 3.15 | Yes | **CI suite passed** on 2026-12-23 (same run) |
| Windows x64, Python 3.11 and 3.15 | Yes | **CI suite passed** on 2026-12-23 (same run) |
| macOS Intel, Windows arm64, Alpine | Not checked | Never run |

The CI suite was 152 tests then; 22 more were skipped there (see below). The first run failed on Linux and Windows, because symbols of fonts that are not installed were lost (`PARSER_VALIDATION.md`, section 8). The 54 real documents have been checked on macOS arm64 only, so passing CI is not a claim of production readiness on Linux or Windows.

## Worker isolation (ADR-013)

The table above lists the CI run before this feature. On 2026-12-23 the suite passed again with it, on all eight
combinations of Linux x64, Linux arm64, Windows x64 and macOS arm64 with Python 3.11 and 3.15 ([CI run](https://github.com/rly09/TokenLess/actions/runs/51295147767)).
It had 232 tests then:

| | Passed | Skipped | Skipped because |
|---|--:|--:|---|
| macOS arm64, developer computer | 232 | 0 | |
| Linux and macOS in CI | 210 | 22 | 18 need PyMuPDF, 4 need the real documents |
| Windows in CI | 206 | 26 | Also four for what Windows does not offer: limits on file size and processor time, the check of the Unix resource limits, and clean-up after the application is killed |

The layout work (`LAYOUT_REPORT.md`) raised the suite to 309 tests. All pass locally on macOS arm64 with Python 3.15.
In CI they pass on all eight combinations above, except for 22 to 26 tests that are skipped there ([CI run](https://github.com/rly09/TokenLess/actions/runs/51313060316), `LAYOUT_VALIDATION.md`).

The macOS memory limit was tested on macOS 26 and 27. Older versions were not tested. Section 11 of
`SECURITY_PRIVACY.md` lists what each platform enforces. The cost of isolation was measured on macOS only.

## Installed packages

`scripts/clean_install_test.py` builds a new environment outside the checkout and uses the wheels there: `setup`, `doctor`, questions, `optimize`, context packs, an MCP client,
hybrid search and the desktop service.

| | Result |
|---|---|
| macOS arm64, Python 3.15 | **Passed** on 2026-12-24, on the developer computer |
| Linux x64, Windows x64, macOS arm64; Python 3.11 and 3.15 | **Passed** on 2026-12-24, with context packs ([CI run](https://github.com/rly09/TokenLess/actions/runs/51619037712)) |
| Linux arm64 | Not run. Wheels exist for all dependencies |

The PDF is a small generated report, and the MCP client is a script, not an AI application.

## Context packs

| Part | Linux x64 | Linux arm64 | Windows x64 | macOS arm64 |
|---|---|---|---|---|
| Format, storage, text within a budget, form, `tokenless pack`, MCP tools | CI | CI | CI, except the test of file permissions | CI |
| Installed from wheels: create, export, import, verify, render, load through MCP | CI | Not run | CI | CI |
| Five sample tasks through three MCP sessions, and through files, **played by a script** | CI | CI | CI | CI |
| The same five tasks with a real model in two agents | **Not done** | **Not done** | **Not done** | **Not done** |
| Transfer between two live chat websites | **Not done** | **Not done** | **Not done** | Once, ChatGPT to Claude |

So the program works on all four, and **whether a real AI tool continues well from a pack is not known on any of them**.

## MCP server

Its tests pass in CI on all platforms of the latest full run, except that Windows skips the tests for links and Ctrl+C. The client in these tests is a script.

## Trials by hand

All on macOS arm64, on 2026-12-24. None was repeated on Linux or Windows.

| Trial | Result | Record |
|---|---|---|
| Codex with a real model (`gpt-6-luna`), questions about one paper | 7 of 8 answers complete and correct; the eighth is correct since a fix. Without context packs | `MCP_PHASE_B_REPORT.md` |
| Claude Code | Connects and calls the tools, with a scripted stand-in for the model. **No real model** | `MCP_SERVER.md`, section 6 |
| Antigravity | Accepts the configuration. **Connection not tested** | `MCP_SERVER.md`, section 6 |
| Claude Desktop, Cursor, VS Code | **Not tested** | |
| Desktop interface and window | Used with three public documents and one locked file | `DESKTOP_APP.md`, section 6 |
| Context pack from ChatGPT's website to Claude's, by copy and paste, 2026-12-24 | Done once. The copied reply had lost its heading markers (`IMPLEMENTATION_ASSESSMENT.md`, section 9) | |
| Context packs in two coding agents with a real model | No result recorded. Needed to close M2 (`PRODUCT_ROADMAP.md`, section 6) | |

## Desktop application

| Part | Linux x64 | Linux arm64 | Windows x64 | macOS arm64 |
|---|---|---|---|---|
| Service: import, index, search, evidence, drawing, deletion, access check | CI | CI | CI | CI and by hand |
| Built package installs with wheels only, starts, imports, searches and draws | CI | Not run | CI | CI |
| Interface in a browser | Not run | Not run | Not run | By hand, Python 3.15 |
| Native window | Not run | Not run | Not run | By hand, macOS 27, Python 3.15 |

"CI" means Python 3.11 and 3.15. So the service is confirmed on all four, and **the application as a user sees it on macOS only**.
CI searches by meaning with a stand-in for the embedding model.

pywebview is not installed in CI, because `proxy_tools` has no wheel. For Windows, wheels of its other part, pythonnet, exist for both
Python versions; whether the window works there is not known. On Linux it needs GTK or Qt.

One test of the memory limit failed in two early runs on macOS, first by too little memory, then by too much. The limit counts addresses
and is not exact there (`SECURITY_PRIVACY.md`, section 11). The test now stays far from the edge.

## Browser extension

| Part | Result |
|---|---|
| Side panel | Passed in Chrome 159 and Brave on macOS arm64, 2026-12-25, by an automatic test that is not in CI. Windows, Linux and Edge: not run |
| Connection to the installed TokenLess | Passed in the same test with Chrome 159 and Brave on macOS arm64. **Windows and Linux: `tokenless browser install` refuses, because it was not tried there.** Edge: not run |
| Insertion on ChatGPT without an account | Passed on the real website in Chrome 159 and Brave, macOS arm64, 2026-12-25 |
| Insertion on ChatGPT and on Claude with an account | Passed on the real websites in Chrome 159, macOS arm64, 2026-12-25, **by hand**. In Brave on test pages only |
| Insertion on Gemini and Perplexity without an account | Passed on the real websites in Chrome 159 and Brave, macOS arm64, 2026-12-25. Very long texts are cut off by Gemini and refused by Perplexity |
| Insertion on Gemini and Perplexity with an account | Passed on the real websites, macOS arm64, 2026-12-25, **by hand** |

## Windows details

- `.gitattributes` keeps line endings as LF and PDFs binary, because goldens and hashes are compared exactly.
- Tests no longer import the Unix-only module `resource`.
- Files are read and written with an explicit encoding.

## What CI does not cover

- Language models, AI applications and chat websites. See "Trials by hand".
- Pull requests run only some of the combinations (ADR-029). A claim in this file needs a full run: a push to `main`, or a manual run with the scope `full`.
- Very long words in a PDF: they can still make a search very slow. The fix is written, but not committed or merged, and waits for approval (C5 in `PRODUCT_ROADMAP.md`).
- The comparison with PyMuPDF, which is not installed there (ADR-008). Those tests are skipped.
- The four real documents behind the accepted exceptions, which are not redistributed. The generated versions run.
