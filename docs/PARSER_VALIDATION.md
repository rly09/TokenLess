# Parser Validation on Real Documents

- Date: 2026-12-23
- Versions: PyMuPDF 1.28.2, pypdfium2 5.16.0, pypdf 7.4.2, fontTools 4.69.1
- Status: validation complete. **The owner accepted the four exceptions and the migration on 2026-12-23** (ADR-008). pypdfium2 is now the default.
- Sections 1 to 7 describe the state before the migration. Section 8 lists what changed after it.

## 1. Result

**The gate in `PARSER_EVALUATION.md` is not met as written.** pypdfium2 fails condition 1 on 4 of 54 documents.

| Condition | Result for pypdfium2 |
|---|---|
| 1. No document loses more than 0.5 points of word recall | **Fails on 4 of 54** |
| 2. Pages with unreadable symbols are reviewed, and losses are acceptable or recovered | Reviewed. Acceptable except in one paper |
| 3. No page falls back to raw text because of the parser | Passes on all 2,099 pages. PyMuPDF fell back on 24 |

**Recommendation: migrate to pypdfium2, if the owner accepts the four exceptions below.** One of them is a real but small loss. The others are differences in word spacing. On maths, tables and financial documents, pypdfium2 with our adapter is now equal to or better than PyMuPDF.

This result needed adapter fixes. The unmodified adapter failed on 3 of 31 documents and handled tables badly (section 5).

### The four exceptions

| Document | Loss | Cause | Real loss? |
|---|--:|---|---|
| arXiv 2109.03204 | 0.86 | Letters such as ℕ and 𝟙 drawn with bitmap fonts that do not say which letter they are. pypdfium2 marks them unknown. PyMuPDF returns the letter code, which is right here and wrong for other bitmap fonts | **Yes**, on 68 of 94 pages. Marked with a warning |
| arXiv 2405.05394 | 0.51 | `dt` and `dz` in equations, where the HTML has `d t`. Over the limit by 0.01 | No |
| NBS J. Res. 45, 255 (1950) | 3.62 | PyMuPDF splits OCR words ("t he"), so correctly joined words count as lost | No |
| NBS J. Res. 49, 409 (1952) | 5.25 | Same | No |

For the two NBS scans I read 49 lines from the page images. pypdfium2 reproduced 38 of them exactly and PyMuPDF 33.

## 2. Documents

54 documents, 2,099 pages. `research/validation/corpus.json` records the source, license and SHA-256 of each. The files are downloaded to a git-ignored folder and are not redistributed.

| Group | Documents | License |
|---|--:|---|
| LaTeX papers from arXiv | 29 | CC BY 4.0 (27), CC0 (2) |
| Financial and government documents (Federal Reserve, BEA, OCC, IRS, US budget, Federal Register) | 15 | US government works |
| Scans (patents, NBS publications, Statutes at Large) | 10 | US government works, or published before 1930 |

- **Development set (31):** chosen before any result was seen, then used to fix the adapter.
- **Held-out set (23):** chosen after the first round of fixes was frozen. Papers were picked by a fixed rule: the first two openly licensed May 2024 submissions in each of six arXiv categories.

SEC, BLS, GAO, NASA and FDIC refuse automated downloads, so their documents are not included. In particular, **no company 10-K filing was tested**.

## 3. Method

Both parsers read the same bytes, checked by hash, and every later stage was identical.

- **Word recall:** against the official HTML version for 27 papers. Other documents have no reference, so the score is the share of PyMuPDF's words that pypdfium2 also found. That treats PyMuPDF's own errors as correct.
- **Letters missing:** letters and digits that only one parser found on a page. Spacing and order do not affect it.
- **Page checks:** 101 table rows, 66 neighbouring passages and 49 OCR lines, transcribed by eye from page images.

Reproduce:

```bash
.venv/bin/python scripts/fetch_corpus.py
cd research
../.venv/bin/python -m validation.run_validation --set development
../.venv/bin/python -m validation.run_validation --set held-out
../.venv/bin/python -m validation.page_checks
```

The IRS replaces its PDFs each year at the same address. The script then reports a changed file instead of using it.

## 4. Results

Cells are PyMuPDF / pypdfium2, with the final adapter. Full tables are in `research/validation/results_*.md`.

### Maths symbols

| Papers with an HTML version | Development (16) | Held-out (11) |
|---|--:|--:|
| Mean recall of maths symbols | 86.0% / 90.2% | 84.5% / 93.9% |
| Papers where pypdfium2 is better, equal, worse | 13, 3, 0 | 9, 2, 0 |
| Mean word recall | 96.3% / 96.4% | 96.8% / 96.9% |
| Papers with better word order (word pairs) | 13 of 16 | 9 of 11 |

- **PyMuPDF returns wrong letters without a warning** for large symbols in common TeX fonts: `Z` for ∫, `X` for ∑, `b` for a hat accent. Most letters "missing" from pypdfium2 in papers are of this kind.
- **pypdfium2 still marks 812 characters as unknown**, on 95 pages of 14 papers. 473 are in the paper named in section 1. The rest are mainly labels in figures, icons, brace pieces, and the bar of `↦` (its arrow is kept).

### Tables

| Page | Rows | Row kept together | Every value in its own cell |
|---|--:|--:|--:|
| BEA GDP Q1 2024, p9 | 8 | 8 / 8 | 0 / 8 |
| OCC report 2022, p17 | 16 | 16 / 16 | 16 / 16 |
| IRS 15-T, p14 | 10 | **0** / 10 | 0 / 10 |
| Fed H.4.1, p6 | 11 | **0** / 11 | 0 / 11 |
| Fed statements 2022, p8 | 8 | 8 / 8 | 0 / 8 |
| IRS 527, p16 | 11 | **0** / 11 | 0 / 11 |
| *Confirmation:* IRS 946, p89 | 8 | **0** / 8 | 0 / 8 |
| *Confirmation:* Fed statements 2023, p36 | 8 | 8 / 8 | 0 / 8 |
| *Confirmation:* IRS 15-B, p6 | 7 | 7 / 7 | 7 / 7 |
| *Confirmation:* Fed Z.1, p21 | 8 | 8 / 8 | 8 / 8 |
| *Confirmation:* BEA GDP Q4 2023, p16 | 6 | 5 / 5 | 0 / 5 |
| **Total** | **101** | **60 / 100** | **31 / 100** |

I transcribed the confirmation pages before reading the frozen adapter's output for them. The pages were new, but the documents and publishers were not.

- Where data rows have no line between them, PyMuPDF stacks a whole column in one cell. On IRS 15-T it also puts amounts beside the wrong wage range.
- PyMuPDF reported 13 tables in one paper (arXiv 2405.01087). The page I checked shows only chart grids. pypdfium2 reported none.
- Counting tables would have been misleading, so it is not used as a score.

### Columns and reading order

Both parsers placed the same 65 of 66 passages in order, on five pages with two or three columns, including a double-page spread. Both put one table caption on IRS 527 p16 too early. That logic is in our own code.

### Scans

- Both flagged the same 39 pages as needing OCR, and none differently. OCR itself is not built yet.
- Scans that already contain OCR text were read by both. On four of these six, pypdfium2 kept at least 99.6% of PyMuPDF's words. The other two are the NBS exceptions.

### Missing text, tokens and speed

- **Financial documents:** in 14 of 15, pypdfium2 found every letter and digit that PyMuPDF found. IRS 550 lacks nine; seven are on a page where text beyond the page edge is dropped with a warning.
- **US budget:** PyMuPDF returned 36,880 unreadable characters, including dot leaders in the contents. pypdfium2 returned none.
- **Tokens:** pypdfium2's Markdown is 2.8% larger. These are local `o200k_base` counts of text, not provider usage.
- **Speed:** 373 s / 218 s in total, reversing the Phase 0 result. These are single runs with other work in parallel.

## 5. What was wrong, and what was changed

All changes are in the pypdfium2 adapter. The default parser was not touched, and its golden files are unchanged.

| Problem found | Fix |
|---|---|
| Large maths symbols and `fi`/`fl` in IRS 946 were unreadable | Look up the glyph's name in the PDF font |
| Real tables missed; two pages broken into loose cells | Accept tables without side borders, use shading as borders, split data rows by baseline |
| Charts reported as tables | Reject nearly empty grids |
| OCR words split or joined | Separate spacing rule for invisible OCR text |
| Text drawn right to left came out reversed in a table | Use PDFium's own order on unrotated pages |
| **Form field values missing, with no warning** | Merge form fields into the page in memory. The file is not changed |

The last problem would have dropped the values from a filled-in tax form. None of the three conditions detects it. The letter comparison did, and it is now part of the validation.

### Results before and after

| Run | Condition 1 failures |
|---|---|
| Development set, original adapter | 2109.03204 (0.83), IRS 946 (0.54), NBS 1950 (3.16) |
| Development set, final adapter | 2109.03204 (0.86), NBS 1950 (3.62) |
| **Held-out set, first run** | 2405.05394 (0.51), NBS 1952 (5.25) |
| Held-out set, final adapter | The same two, same values |

The held-out first run is the fairest figure for text. Table and form fixes came later and used some held-out documents, so their results are less independent. First-run files are kept as `results_*_first_run.*`.

### Permissive components considered

| Component | License | Outcome |
|---|---|---|
| pypdf + fontTools | BSD-3-Clause, MIT | **Used** to read glyph names. No further dependencies on Python 3.11 or newer |
| pdfminer.six | MIT | Used once to inspect fonts, then removed. It exposes the same names but adds `cryptography` and `charset-normalizer`. It cannot identify the bitmap letters either, because the PDF does not contain that information. It was not benchmarked as a full parser |

## 6. Remaining limits

- Bitmap TeX fonts: letters stay unknown. Reading them needs OCR of the glyph image.
- Borderless tables become plain rows, and their headers are not linked to the columns.
- Some multi-row cells keep several values, for example in arXiv 2306.07473 p8.
- We now maintain about 1,040 lines of adapter code, against about 190 for PyMuPDF. This is the main cost of migrating.
- Form fields that store a value but no appearance were not tested.

All 136 tests pass on Python 3.11 to 3.15, on macOS arm64 only.

**Not tested:** Linux, Windows and Intel Macs; company 10-K filings; phone photos and other poor scans; languages other than English; long fuzzing. Another 676 damaged files caused no crash (332 of them with the final adapter), and the slowest took 4.1 s.

## 7. If the owner approves

1. Record the decision in ADR-008, naming the four accepted exceptions.
2. Make pypdfium2 the default, and move its three packages into the main dependencies.
3. Regenerate the golden files and review the differences.
4. Run the tests on Linux and Windows before any release.
5. Keep PyMuPDF for development comparisons only, and take legal advice on that use.
6. Ship the third-party notices, including those of pypdf and fontTools.

If the exceptions are not acceptable, keep PyMuPDF and ask Artifex for a price. Its silent symbol errors, misplaced table rows and 24 fallback pages would then need their own fixes.

## 8. After the migration

The migration changed the adapter in three ways. The full validation was run again afterwards.

| Change | Effect on the 2,099 pages |
|---|---|
| **Wrong stars from numbered glyphs.** PDFium reads a glyph named `a50` as Zapf Dingbats, so `□ϕ` in arXiv 2310.04568 came out as `✷ϕ` without a warning. It is now U+FFFD with `UNMAPPED_CHARACTERS` | 3 characters on 2 pages |
| **Form values.** Stored values without a drawn appearance are now extracted. A filled field whose value does not reach the text is reported as `FORM_FIELDS_NOT_EXTRACTED` | None; the corpus has no filled forms |
| **Scans with a stamp, and text drawn as shapes**, are reported as `OCR_RECOMMENDED` | 4 pages: 2 photo covers, 2 full-page figures |

Text, blocks and tables are otherwise identical on every page, and no page fell back to raw text.

The first CI run then found a fourth problem, which macOS had hidden:

| Change | Effect on the 2,099 pages |
|---|---|
| **Lone symbols dropped without a warning.** PDFium skips a text object without width. A single symbol has none if its font is not embedded and the computer has no such glyph, so `x ≤ y` lost its sign on Linux and Windows. Such symbols are now read, or marked U+FFFD | 215 characters recovered from the text layers of two scans (42 pages of NBS J. Res. 45-255 and 49-409), none lost |

This lowers two accepted exceptions: NBS 1950 from 3.62 to 3.44, and NBS 1952 from 5.25 to 5.14. The other two are unchanged.

Text of size zero is still skipped. Two arXiv papers hide about 45,000 characters of formula source in it, which no reader sees. `tests/unit/test_missing_fonts.py` runs PDFium without any installed fonts, so every platform now tests this case.

Still true after the migration:

- **No company 10-K filing has been tested.** The financial documents come from the Federal Reserve, BEA, OCC, IRS and the US budget. Filings use other layouts, such as inline XBRL exports, long notes and nested tables, so do not claim that they work. To close the gap, a person must download at least five filings from different companies, because SEC refuses automated downloads. Record them in `corpus.json`, transcribe table rows by eye, and run the same checks.
- One wrong symbol remains: `✏` for ϵ, three times on arXiv 2306.07473 p5, inside a figure. The font has ordinary glyph names there, so nothing marks it as doubtful.
- Filled forms were tested on generated files only, not on real completed forms.
