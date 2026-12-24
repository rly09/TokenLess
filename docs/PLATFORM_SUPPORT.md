# Platform Support

A platform is supported only after the full test suite has passed on it. Wheels being available is not support.

| Platform | Wheels for all pinned dependencies | Tests |
|---|---|---|
| macOS arm64, Python 3.15 | Yes | **Passed** on 2026-12-23: the full suite locally, and the CI suite ([CI run](https://github.com/rly09/TokenLess/actions/runs/51280806817)) |
| macOS arm64, Python 3.11 | Yes | **CI suite passed** on 2026-12-23 (same run) |
| macOS arm64, Python 3.12 to 3.14 | Yes | Passed before the migration; not run again since |
| Linux x64 and arm64 (Ubuntu), Python 3.11 and 3.15 | Yes | **CI suite passed** on 2026-12-23 (same run) |
| Windows x64, Python 3.11 and 3.15 | Yes | **CI suite passed** on 2026-12-23 (same run) |
| macOS Intel, Windows arm64, Alpine | Not checked | Never run |

The CI suite is 152 tests; 22 more are skipped there (see below). The first run failed on Linux and Windows, because symbols of fonts that are not installed were lost (`PARSER_VALIDATION.md`, section 8). The 54 real documents have been checked on macOS arm64 only, so passing CI is not a claim of production readiness on Linux or Windows.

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

## MCP server

Tested on macOS arm64 with Python 3.15 only. Wheels of all its dependencies exist for the platforms in CI. The CI workflow
includes its tests, but has not run with them yet.

## Desktop application

Tested on macOS 27 arm64 with Python 3.15 only, the window as well as the browser. The CI workflow includes its tests, but has not run
with them yet. CI does not install pywebview, so the window is only ever tested by hand.

## Windows details

- `.gitattributes` keeps line endings as LF and PDFs binary, because goldens and hashes are compared exactly.
- Tests no longer import the Unix-only module `resource`.
- Files are read and written with an explicit encoding.

## What CI does not cover

- The comparison with PyMuPDF, which is not installed there (ADR-008). Those tests are skipped.
- The four real documents behind the accepted exceptions, which are not redistributed. The generated versions run.
