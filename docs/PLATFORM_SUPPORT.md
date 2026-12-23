# Platform Support

A platform is supported only after the full test suite has passed on it. Wheels being available is not support.

| Platform | Wheels for all pinned dependencies | Tests |
|---|---|---|
| macOS arm64, Python 3.15 | Yes | **Passed** on 2026-12-23, after the migration |
| macOS arm64, Python 3.11 to 3.14 | Yes | Passed before the migration; not run again since |
| Linux x64 and arm64 (glibc), Python 3.11 and 3.15 | Yes, resolved with pip | **Never run** |
| Windows x64, Python 3.11 and 3.15 | Yes, resolved with pip | **Never run** |
| macOS Intel, Windows arm64, Alpine | Not checked | Never run |

**TokenLess is not ready for production on Linux or Windows.** The workflow `.github/workflows/ci.yml` covers them. Until a run has passed, treat both as untested. When it passes, update this table with the date and a link to the run.

## Prepared for Windows, still unproven

- `.gitattributes` keeps line endings as LF and PDFs binary, because goldens and hashes are compared exactly.
- Tests no longer import the Unix-only module `resource`.
- Files are read and written with an explicit encoding.

## What CI does not cover

- The comparison with PyMuPDF, which is not installed there (ADR-008). Those tests are skipped.
- The four real documents behind the accepted exceptions, which are not redistributed. The generated versions run.
