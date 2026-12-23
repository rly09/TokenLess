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

**Tested on macOS arm64 with Python 3.15 only**, on 2026-12-23. The CI runs in the table above are older than this
feature. The Linux and Windows code has been type-checked, but never run. Section 11 of `SECURITY_PRIVACY.md` lists
what each platform enforces.

## Windows details

- `.gitattributes` keeps line endings as LF and PDFs binary, because goldens and hashes are compared exactly.
- Tests no longer import the Unix-only module `resource`.
- Files are read and written with an explicit encoding.

## What CI does not cover

- The comparison with PyMuPDF, which is not installed there (ADR-008). Those tests are skipped.
- The four real documents behind the accepted exceptions, which are not redistributed. The generated versions run.
