# Parser Evaluation: PyMuPDF and pypdfium2

- Date: 2026-12-23
- Versions: PyMuPDF 1.28.2, pypdfium2 5.16.0 (PDFium build 8216)
- Status: evaluation complete. Migration to pypdfium2 was accepted on 2026-12-23 (ADR-008)
- **Superseded in part:** the gate below was run on 54 real documents. See `PARSER_VALIDATION.md` for the current recommendation, adapter and dependencies. The figures below describe the adapter before those fixes.

## 1. Recommendation

**Migrate to pypdfium2, after one gate: a check on real LaTeX papers, financial filings and scans.**

- On the Phase 0 corpus, pypdfium2 with our adapter matched PyMuPDF on every fidelity metric, and was equal or slightly better against the two independent reference texts.
- It is permissively licensed, so all five product options stay open: open-source tool, desktop app, paid extension, SDK or API, and enterprise product.
- The measured costs are slower extraction and weaker maths symbols. The adapter marks symbols it cannot read instead of guessing.

PyMuPDF remains the default until the gate passes. Nothing has been removed.

### Why not the other two outcomes

| Option | Assessment |
|---|---|
| Retain PyMuPDF, buy a commercial license | No extraction advantage on this corpus justifies it. It adds a cost and a vendor dependency to every product form. Reconsider if the gate fails. No price was requested. |
| Ship several interchangeable backends | Shipping PyMuPDF as one of them does not remove its license question. It also doubles testing, because each backend needs its own tuning. |

Keep the `Parser` interface either way. It made this comparison possible, and allows another change later.

### The gate

Before switching the default, run both parsers on at least 20 real PDFs with recorded licenses, including LaTeX papers with maths. Proposed pass conditions:

1. No document loses more than 0.5 points of word recall against PyMuPDF or a reference text.
2. Pages with `UNMAPPED_CHARACTERS` are reviewed, and the lost symbols are acceptable or recovered.
3. No page needs the integrity fallback because of the parser.

## 2. Licenses

I read the license files shipped in the pypdfium2 wheel. This is a technical review, not legal advice.

| Component | License | Closed-source use |
|---|---|---|
| PyMuPDF and MuPDF | AGPL-3.0 or Artifex commercial | Needs the commercial license |
| pypdfium2 | BSD-3-Clause, Apache-2.0 | Allowed with notices |
| PDFium | BSD-style | Allowed with notices |
| AGG 2.3, FreeType (FTL), HarfBuzz, ICU, Little CMS, libjpeg-turbo, libpng, libtiff, OpenJPEG, zlib, libyuv | Permissive | Allowed with notices |
| abseil, highway, LLVM libc, fast_float, dragonbox, simdutf | Apache-2.0, MIT or Boost | Allowed with notices |

Points to know:

- **Ship the notices.** Every binary distribution must include PDFium's license and those of its dependencies. FreeType and libjpeg-turbo also ask for a credit in the documentation.
- **No copyleft component was found in the macOS build.** ICU's license file contains GPL text, but for build scripts (`pkg.m4`, `config.guess`) that carry the Autoconf exception and are not compiled into the library. The LLVM files only mention GPL to grant compatibility.
- **Alpine Linux (musl) wheels** may include the GCC runtime, whose exception normally permits this. Check it only if you ship on Alpine.
- **V8 and XFA are not in the installed build** (its feature flags are empty), so PDF JavaScript cannot run.

Have a lawyer confirm this before the first commercial release. The review must be repeated at each upgrade, because PDFium's dependencies change.

## 3. Method

Both parsers ran behind the same `Parser` interface, on the same 14 documents: 8 fixtures with ground truth (35 pages) and 6 real Bash documents (265 pages). Every stage after parsing was identical. Each parser and document pair ran in its own process.

Reproduce, from `research/`:

- `python -m phase0.compare_parsers --corpus DIR` writes `results/parser_comparison.{json,md}`.
- `python -m phase0.parser_probes` prints `results/parser_probes.json`.

The adapter's distance thresholds were adjusted while looking at this corpus. Agreement on new documents may be lower, which is why the gate exists.

## 4. Results

Each cell is PyMuPDF / pypdfium2.

### Fidelity and characters

| Measure | Result |
|---|---|
| Ground-truth metrics after optimization, 8 fixtures | Identical on all 8 |
| Word recall against HTML, `bash` | 98.61% / 98.64% |
| Word recall against HTML, `bashref` | 92.57% / 92.58% |
| Same, raw extraction only, `bash` | 96.04% / 98.09% |
| Same, raw extraction only, `bashref` | 90.72% / 92.43% |
| Character agreement between parsers | 99.96% or higher on every document |
| Pages that fell back to raw text | 0 / 0 |

Raw recall is higher for pypdfium2 mainly because it already expands ligatures ("ﬁ" to "fi"); our cleanup does the same for PyMuPDF later.

**Page references:** facts are scored on their own page, and all fixtures scored the same. On the real documents the least similar single page still shared 97.9% of its words.

### Token counts

Local `o200k_base` counts of text, not provider usage.

| Document | Raw | Markdown |
|---|--:|--:|
| article | 9,034 / 8,821 | 8,532 / 8,532 |
| bash | 51,978 / 50,828 | 48,528 / 48,421 |
| bashref | 96,479 / 94,530 | 93,145 / 92,690 |
| builtins | 14,167 / 14,148 | 13,547 / 13,487 |
| rbash | 370 / 368 | 367 / 367 |
| rose94 | 10,683 / 10,490 | 10,159 / 10,156 |

Markdown differs by less than 0.5% on every document. The parser choice is not a token-saving decision.

### Speed and memory

| Measure | PyMuPDF | pypdfium2 |
|---|--:|--:|
| `bash`, 65 pages | 1.07 s | 2.31 s |
| `bashref`, 158 pages | 2.40 s | 3.05 s |
| `builtins`, 17 pages | 0.27 s | 0.61 s |
| `financial_tables`, 4 pages | 74 ms | 35 ms |
| Peak process memory, `bash` | 105 MB | 117 MB |
| Peak process memory, `bashref` | 103 MB | 98 MB |
| Memory added by importing the library | 38 MB | 13 MB |
| Installed size | 58 MB | 8.5 MB |

pypdfium2 took between 0.5 and 2.4 times as long, and was slower on 12 of 14 documents. The cost is one Python-to-C call per character property. That is about 50 ms per page at worst here, which is acceptable for a local tool. Both libraries are imported in every comparison process, so the peak figures include about 80 MB of shared baseline.

### Capabilities

| Capability | PyMuPDF | pypdfium2 |
|---|---|---|
| Ruled tables, merged cells, dashed rules | Yes | Yes, with our own detector |
| Tables without an outer border | No | No |
| Two interleaved columns | Yes | Yes |
| Three interleaved columns | No | No |
| Landscape page, lines rejoined | **No** | Yes |
| Text outside the page | Dropped silently | Dropped with a warning |
| Invisible and white text | Extracted | Extracted |
| Maths glyph names without a Unicode map | 36 of 38 | **28 of 38**, the other 10 marked unknown |
| Title, author, outline | Yes | Yes |
| Links | Yes | Raw C API only; not tested |
| Rendering at 150 dpi | 1.9 ms per page | 2.7 ms per page |

- Rendered pages differed by 1.3% on average, so pypdfium2 can supply page images for OCR later.
- Column repair is in our own code, so its limits are the same for both.
- **Defect found in the current default:** the PyMuPDF adapter does not rejoin wrapped lines on ordinary landscape pages. No text is lost. It has not been fixed.

### Unreadable symbols

PDFium does not know some glyph names that LaTeX fonts use, such as `angbracketleft` and `floorleft`. It returns the font's internal code, so `⟨ESC⟩` in the Bash manual came out as `hESCi`. It also sets an error flag, so the adapter writes U+FFFD and adds `UNMAPPED_CHARACTERS` instead of a wrong letter.

This affected 17 of 158 pages in `bashref`, 4 of 65 in `bash` and 1 of 13 in `rose94`. PyMuPDF read the `bashref` symbols correctly. In `bash` and `rose94` neither library can read or draw the `||` operator, which the HTML manual confirms. PyMuPDF returned `ïï` with no warning; our adapter marks it unknown.

### Robustness

600 randomly damaged PDFs per parser produced no crash, hang or unstructured error in either. The slowest took 0.25 s. This is a small test; both libraries are C or C++ code reading untrusted input, so process isolation is still required.

## 5. Compatibility

**Python:** all 117 tests passed on 3.11, 3.12, 3.13, 3.14 and 3.15 with both parsers installed, on macOS arm64 only. The pypdfium2 wheels do not depend on the Python version.

**Platforms**, from the published wheels. Only macOS arm64 was run.

| Platform | PyMuPDF 1.28.2 | pypdfium2 5.16.0 |
|---|---|---|
| macOS arm64 | 11 or newer | 13 or newer |
| macOS Intel | 10.15 or newer | 13 or newer |
| Windows x64, x86, arm64 | Yes | Yes |
| Linux x64, arm64 | glibc 2.28 or newer | glibc 2.17 or newer |
| Alpine (musl) | x64 | x64, arm64 and others |
| Android, 32-bit ARM, RISC-V, POWER, s390x | No | Yes |
| WebAssembly (Pyodide) | Yes | Yes |

pypdfium2 needs a newer macOS but covers more Linux and mobile targets.

## 6. What had to be rebuilt

PyMuPDF supplies lines, blocks and tables. PDFium supplies positioned characters. The adapter adds about 680 lines, compared with about 190 for PyMuPDF.

| Feature | State |
|---|---|
| Lines, word gaps, paragraphs | Built |
| Superscripts, subscripts, bold and monospace detection | Built |
| Ruled-table detection with merged cells | Built |
| Line-end hyphens, ligatures, content order, page rotation | Built |
| Recovery of maths glyph names | **Not built.** PDFium has no function for them. Options: a table for the standard TeX fonts, or a second permissive parser such as pdfminer.six (MIT) for affected pages. |
| Links, outline and metadata in our document model | Not built for either parser |
| Borderless tables, three or more columns | Not built for either parser |

Headers, footers, column order, hyphen joining, integrity checks and Markdown did not change.

## 7. Maintenance

| | PyMuPDF | pypdfium2 |
|---|---|---|
| Engine | MuPDF, by Artifex | PDFium, by Google, used in Chrome |
| Python package | Company-maintained | Mostly one maintainer (3,167 commits; the next person has 7) |
| Releases | 1.28.2 is our pin; 2.x adds ONNX Runtime (ADR-007) | 14 stable releases since April 2026 |
| Known vulnerabilities listed on PyPI | None | None |

- The single maintainer is the main long-term risk. The package is a thin layer over PDFium's C API, so we could maintain our own binding if needed.
- Staying on PyMuPDF means staying on a 1.x pin or accepting the heavier 2.x.
- PDFium is not thread-safe. Run one parser per process, which the planned worker process already does.

## 8. Not tested

- Real LaTeX papers, filings and scans, and languages other than English.
- Any run on Linux, Windows or Intel Macs.
- Long fuzzing runs.
- Text extraction with PyMuPDF 2.x.

## 9. If the migration is approved

1. Collect the gate corpus and run the comparison.
2. Decide how to recover maths symbols, using the results.
3. Make pypdfium2 the default and regenerate the golden files. Only `interleaved_columns` differs today, in paragraph breaks.
4. Move `pymupdf` out of the package dependencies. Tests and research scripts also use it, so either replace it there or keep it as a development-only tool after legal advice.
5. Add the third-party notices to the distribution.
