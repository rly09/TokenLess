# Migration Report: PyMuPDF to pypdfium2

- Date: 2026-12-23
- Decision: ADR-008, accepted
- State: complete. This report describes the state before the first commit.

## 1. Result

- pypdfium2 5.16.0 is the default parser. The installed package works without PyMuPDF.
- The `Parser` interface, the integrity check, the raw-text fallback, page references and `UNMAPPED_CHARACTERS` work as before.
- The 54-document validation gives the same outcome as before: the same four exceptions with the same values, and no page falling back.
- **Tested on macOS arm64 only. TokenLess is not ready for production on Linux or Windows.**

## 2. Behaviour changes

| Change | Reason |
|---|---|
| Characters that PDFium guesses from a glyph number are marked unknown | Found during this work: `□ϕ` came out as `✷ϕ` without a warning |
| Stored form values without a drawn appearance are extracted; any filled field missing from the text gives `FORM_FIELDS_NOT_EXTRACTED` | They were dropped silently |
| `document.pages_requiring_ocr` lists scanned pages. A new warning, `OCR_RECOMMENDED`, and a note in the Markdown cover stamped scans and text drawn as shapes | A stamp was enough to hide a scan |
| `tokenless_core.parsers` exports `PdfiumParser`. `PyMuPDFParser` is gone from it | The adapter is no longer shipped |

On the 2,099 corpus pages, text and blocks changed on two pages only (three wrong stars, now unknown). Four pages gained `OCR_RECOMMENDED`.

## 3. Dependencies

| Package | Before | After |
|---|---|---|
| pypdfium2 5.16.0, pypdf 7.4.2, fontTools 4.69.1 | Optional extra | **Production** |
| PyMuPDF 1.28.2 | Production | `requirements-comparison.lock` only |
| tiktoken 0.14.0 | Production | Unchanged |

The `pdfium` extra was removed. `THIRD_PARTY_NOTICES.txt` holds every license file from pypdfium2 (including PDFium and its dependencies), pypdf and fontTools, and is inside the wheel.

## 4. Golden files

All eight were regenerated. Seven are identical. `interleaved_columns.md` has the same 1,372 words in the same order, with different paragraph breaks. Of 16 true paragraphs, 11 now come out exactly, against 8 before. The other five are split in two. PyMuPDF merged neighbouring paragraphs instead.

## 5. Tests

| Run | Result |
|---|---|
| Original 136 tests, before any change | 136 passed |
| Full suite with PyMuPDF installed | **167 passed**: the original 136 and 31 new |
| Full suite in a clean environment without PyMuPDF | 149 passed, 18 comparison tests skipped |
| Wheel with production dependencies only | Smoke test passed |
| Ruff, format check, strict mypy | Clean |
| 54-document validation and page checks | Same verdicts as before |
| CI on Linux, Windows and macOS | **Written, never run** |

- Some of the 136 tests were edited: they create PDFs with ReportLab instead of PyMuPDF, and the encrypted file is now a stored fixture. What they check did not change.
- Each exception has a test on a generated PDF and one on the real document. I removed the protections one at a time in a copy, and the matching tests failed.
- Forms (10 new tests): text, multi-line, choice, tick box, missing and outdated appearances, formatted, hidden and damaged fields.
- After the migration, only Python 3.15 was run. Versions 3.11 to 3.14 passed before it.

## 6. Unresolved risks

1. **Linux and Windows are untested.** All pinned packages have wheels for them, which is not proof.
2. **No company 10-K filing was tested**, so do not claim that filings work (`PARSER_VALIDATION.md`, section 8).
3. **Bitmap maths letters are lost**: 473 characters in one paper, each marked. Issue 0001.
4. One wrong symbol is still not flagged: `✏` for ϵ, three times inside a figure in arXiv 2306.07473.
5. Forms were tested on generated files only. A tick drawn as a shape is reported, not read. XFA forms were not tested.
6. Scans are reported, not read. OCR stays a separate component.
7. PDFium runs in the main process. A crash or hang on a hostile file is not contained yet.
8. Licenses: TokenLess has none, tiktoken and its dependencies have no notices yet, and no lawyer has reviewed the notices or the development use of PyMuPDF.
9. pypdfium2 has mostly one maintainer.

## 7. OCR for maths letters

Investigated, not built. The 683 characters that PDFium cannot map in arXiv papers come from only 53 different glyphs, so each could be recognized once per font. The preferred route is comparing shapes, with permissively licensed fonts and no OCR model. Surya was rejected for its revenue limit. See `issues/0001-bitmap-glyph-recovery.md`.

## 8. Next milestone

**Pass CI on Linux and Windows.** It needs the owner's approval, because it means creating a repository, committing and pushing.

Done when every job in `.github/workflows/ci.yml` passes on Ubuntu x64 and arm64, Windows x64 and macOS, with Python 3.11 and 3.15, and `PLATFORM_SUPPORT.md` links to that run. After that: parsing in a separate process with time and memory limits.

## 9. Files

- **Core:** `pyproject.toml`, `THIRD_PARTY_NOTICES.txt` (new), `pipeline.py`, `models.py`, `serialization/markdown.py`, `parsers/__init__.py`, `parsers/pdfium_parser.py`, `parsers/_glyph_names.py`
- **Moved:** `parsers/pymupdf_parser.py` to `research/pymupdf_reference.py`
- **Repository:** `README.md`, `pyproject.toml`, `requirements-dev.lock`, `requirements-comparison.lock` (new), `.gitattributes` (new), `.github/workflows/ci.yml` (new)
- **Scripts (new):** `build_notices.py`, `smoke_test.py`
- **Research:** `phase0/{builder,compare_parsers,fixtures,parser_probes,run_benchmark}.py`, regenerated `validation/results_*`
- **Tests, new:** `unit/test_accepted_exceptions.py`, `unit/test_forms.py`, `unit/test_scans_and_maths.py`, `unit/test_packaging.py`, `corpus/test_real_documents.py`, `fixtures/locked_aes256.pdf`
- **Tests, changed:** `helpers.py`, `unit/test_foundation.py`, `unit/test_pdfium_parser.py`, `integration/test_fixtures.py`, `golden/interleaved_columns.md`
- **Docs, new:** this file, `PLATFORM_SUPPORT.md`, `issues/`
- **Docs, changed:** `DECISIONS`, `PARSER_VALIDATION`, `PARSER_EVALUATION`, `ARCHITECTURE`, `CORE_ENGINE`, `DEVELOPMENT_ROADMAP`, `INDEX`, `RELEASE_CHECKLIST`, `SECURITY_PRIVACY`, `TECH_STACK`, `TESTING_STRATEGY`
