# Layout Report: Columns, Footnotes and Captions

- Date: 2026-12-23
- Status: implemented and tested on macOS arm64. **Not yet run in CI**, so Linux and Windows are open.
- Parser: pypdfium2 5.16.0, unchanged (ADR-008). No new dependency, no network access, no OCR.

## 1. Result

Paragraphs, footnotes and captions improved on pages that were not used for development. **Reading order did not
improve there.** It is as good as before, not better.

41 held-out pages from 23 real documents, read by eye:

| Check | Before | After, first run | After, final code |
|---|--:|--:|--:|
| Reading order, neighbouring passages | 289 of 297 | 288 | 289 |
| Reading order, all pairs of passages | 1483 of 1509 | **1466** | 1483 |
| Paragraphs continued across a column or float | 8 of 11 | 10 | 10 |
| Paragraphs in exactly one block | 39 of 50 | 44 | 44 |
| Footnotes in a block of their own | 10 of 13 | 11 | 11 |
| Footnotes linked to the right reference | not available | 10 of 13 | 10 of 13 |
| Captions in a block of their own | 34 of 38 | 36 | 36 |
| Captions linked to the right figure or table | not available | 36 of 37 | 36 of 37 |
| Sentences wrongly taken for captions | 0 of 7 | 0 | 0 |

**The first run is the fair test.** It showed a regression on one page, the index of IRS Publication 527 (p. 36). It
was fixed afterwards, so the last column is no longer independent evidence for reading order. The first run is kept in
`research/layout/results_held_out_first_run.md`.

On the 11 development pages, reading order rose from 385 to 397 of 397 pairs. These pages guided the work, so they show
what it was built for and not how well it generalises.

### How independent the held-out pages are

- They were transcribed from page images before their output was read.
- An early version was scored on them once during development. Only its totals were seen: 1466 of 1509 pairs.
  For the old version, the scores of single pages were seen too.
- Changes were also reviewed on whole documents, and some held-out pages belong to those documents.

## 2. What was built

```text
parser          also reports regions of drawings and images, and short horizontal rules
reading order   find gutters -> divide the page recursively -> order each part
footnotes       find notes at column feet and below tables -> link them to references
captions        find printed labels -> link them to one figure or table each
paragraphs      join text interrupted by a column break, float or note
```

**Columns.** A gutter is a white strip with enough prose on both sides. It may cover only part of the page, so the
number of columns can change, and full-width headings, tables and figures divide the page. Tables with text in their
cells are told apart by the order in which the PDF draws them. Without clear evidence, the order of the PDF is kept.

**Footnotes.** A note needs evidence: a raised reference in the text or a rule above it. Small text alone is not enough,
and exponents are excluded. Notes move to the end of their page, one block each. Notes below a table stay there.
`OptimizedPage.footnotes` holds the marker, the block and the referring blocks. An unresolved reference is reported as
empty, never guessed.

**Captions.** `OptimizedPage.captions` holds the printed label, the block, the region of the figure and the blocks inside
it. The caption appears once in the text, unchanged. A sentence such as "Figure 2 shows ..." stays a paragraph.

**What did not change.** The `Parser` interface, the worker process and its limits, and the integrity check for every
page. Nothing is dropped: these steps only divide, order and join blocks. No page of the 54 documents fell back to raw text.

## 3. Before and after

Both documents are works of the US government.

**Three columns** (IRS Publication 946, p. 109). The glossary was read across the columns:

| Before | After |
|---|---|
| Commuting: ... | Commuting: ... |
| **Grantor:** ... | Convention: ... |
| Convention: ... | Declining balance method: ... |
| **Improvement:** ... | Disposition: ... |
| Declining balance method: ... | Documentary evidence: ... |

**A paragraph with footnotes in the middle** (OCC Annual Report 2023, p. 9). Before:

```text
appraising real estate. PAVE is a first-of-

21 See OCC News Release 2022-136, ...

22 See OCC Bulletin 2023-18, ...

its-kind interagency task force dedicated to
```

After. Notes 21 and 22 are at the end of the page and linked to their references:

```text
appraising real estate. PAVE is a first-of-its-kind interagency task force dedicated to identifying ...
```

**Captions** (OCC Annual Report 2023, p. 14). Before, "Figure 2: Capital and Liquidity" was a paragraph without a
relation. Now it is a caption with the label `Figure 2`, the region of the chart and the text inside the chart.

## 4. Tokens

| Set | Before | After | Change |
|---|--:|--:|--:|
| Development, 8 documents | 267,909 | 266,040 | -0.70 % |
| Held-out, 23 documents | 908,345 | 906,066 | -0.25 % |

Counted with the tokenizer `o200k_base` on the Markdown output, text only. **This milestone is not a saving.** The small
difference comes from fewer line breaks. The links are in the data model and not in the Markdown.

A second check does not depend on my reading of pages: sequences of five words from the official HTML of arXiv papers.
On 14 held-out papers, 89.08 % were found before and 89.28 % after; 9 papers rose and none fell. On 3 development papers,
2 rose and 1 fell.

## 5. Time and memory

Parsing and optimizing took **13 to 28 % longer** on seven documents. Peak memory rose by at most 2 MiB. Details are in
`research/layout/results_development.md`.

| Document | Pages | Before | After |
|---|--:|--:|--:|
| arXiv 2403.05602 | 10 | 0.54 s | 0.66 s |
| OCC Annual Report 2023 | 52 | 2.3 s | 3.0 s |
| Federal Reserve Z.1 (measured once) | 208 | 16.4 s | 19.7 s |

A page made to be slow, with 2,000 overlapping lines and 500 drawings, takes 2 to 4 s to optimize in the worst case. It took up to 0.8 s before.
The optimizer runs outside the worker, so the worker's time limit does not cover it.

## 6. Tests

309 tests pass on macOS arm64 with Python 3.15; there were 232. Ruff and strict mypy are clean.

- `tests/fixtures/layout`: six generated PDFs with known truth (two were added later: columns beside a figure or table, and small indents): a three-column paper with footnotes and a full-width
  table, pages with changing columns, several figures, captioned tables, pages rotated both ways, and uncertain columns.
- `tests/unit/test_layout.py`, `test_drawings.py`: rules, counterexamples and hostile input. A property test places
  random lines on a page and checks that each one is kept exactly once.
- `tests/unit/test_isolation.py`: forged answers with bad or too many drawings are rejected.
- `research/validation` was repeated. The same documents fail condition 1 as before, and the page checks are unchanged.
- One older golden file changed, `research_two_column.md`: a paragraph is now joined across the column break.

**Not tested:** Linux, Windows and Python 3.11 with this change. The layout benchmark ran on macOS only.

## 7. Remaining limitations

A later check on new pages found more, including two pages with worse reading order: `LAYOUT_VALIDATION.md`.

1. **No real three-column academic paper was tested.** The real three-column pages are government publications. The
   three-column paper is generated.
2. Columns with short, ragged lines, such as an index, are not detected. They keep the order of the PDF if it draws one
   column after the other. Lists of publications in columns can still be mixed (IRS 946, p. 113).
3. Paragraphs are not joined across pages, and a footnote that continues on the next page is not joined.
4. Scans have no drawings, so captions there have no figure region. A marker that OCR misplaces hides its note.
5. The text of verified tables does not mark raised characters. Notes link to the table, not to the cell.
6. Hidden parts of drawings can make a figure region too large. It is approximate and must not be used to crop.
7. Labels are recognised in English only.
8. A caption links to a figure on the same page only.
9. A page footer in the middle of a column can stay inside the text (IRS 946, p. 109).
10. The Markdown does not show the links yet.
11. The reference list leaves out notes below tables. On the held-out pages, 18 notes were reported and 13 are listed.
    Seven of the reported notes are not in the list; checked afterwards, all seven are real table notes.

## 8. Next milestone

**Recommendation: chunking and lexical retrieval (Phase 2).** Clean-up saves under 1 % here, so real savings must come from
selecting context. The new blocks and links are what chunking needs: a chunk can carry its footnotes, and a caption can
stay with its table.

Before it, or alongside: run CI for this change, and add a few real three-column papers to the corpus.

## 9. Repeat the measurements

Fetch the corpus with `scripts/fetch_corpus.py`, unpack the old version, and run this from `research/`:

```bash
python -m layout.run_benchmark --before /path/to/old/packages/core/src --set held-out
```
