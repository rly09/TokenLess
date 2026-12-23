# Layout Validation Report

Date: 2026-12-23. Branch: `feature/layout-intelligence`, not merged. Engine measured: commit `980d920`, code hash `174643f120794f87`.
The engine was not changed during this validation. `LAYOUT_REPORT.md` describes the feature itself.

## 1. Result

- **CI passes** on Linux x64, Linux arm64, Windows x64 and macOS arm64, with Python 3.11 and 3.15. No platform needed a fix.
- **Links and paragraphs improved** on 18 new pages. Every caption was found, and 9 of 12 were linked to the right figure or table.
- **Reading order got worse** on 2 of the 18 pages and better on none.
- **Recommendation: do not accept ADR-014 as written.** Its column step has not shown a benefit for reading order on
  held-out or evaluation pages. Section 7 proposes how to decide.
- Real three-column papers are still untested. The download list in section 3 needs approval.

## 2. CI

[CI run](https://github.com/rly09/TokenLess/actions/runs/51313060316) on `980d920`, started by hand. All 11 jobs passed.

| Platform | Python 3.11 | Python 3.15 |
|---|---|---|
| Linux x64 | 287 passed, 22 skipped | 287 passed, 22 skipped |
| Linux arm64 | 287 passed, 22 skipped | 287 passed, 22 skipped |
| macOS arm64 | 287 passed, 22 skipped | 287 passed, 22 skipped |
| Windows x64 | 283 passed, 26 skipped | 283 passed, 26 skipped |

The other three jobs are lint with strict types, and a wheel with production dependencies only on Linux and on Windows.

Platform-specific failures: **none**. Skipped tests:

- 18 compare with PyMuPDF, which CI does not install. 4 need the real corpus, which is not in the repository. Both groups pass
  locally on macOS, where all 309 tests ran.
- 4 more on Windows test process limits and clean-up that work differently there.

So the real documents have not been processed on Linux or Windows.

## 3. Proposed research papers

Nothing was downloaded. Only metadata and file sizes were read. **The layouts are expectations, not checked facts.** They will be
checked on the first page image.

| # | Paper | Expected layout | Source | Licence | PDF |
|--:|---|---|---|---|--:|
| 1 | Exposure to arsenic in residential soil (PMC1314914) | three columns, tables | PMC | public domain | 0.3 MB |
| 2 | HYENA study, noise near airports (PMC1310905) | three columns, figures | PMC | public domain | 0.7 MB |
| 3 | Personal exposure to volatile organic compounds (PMC2790512) | three columns, large tables | PMC | public domain | 1.3 MB |
| 4 | Beryllium disease, analytic model (PMC2702415) | three columns, figures | PMC | public domain | 0.6 MB |
| 5 | Model of infant exposure (PMC2661921) | three columns, equations | PMC | public domain | 0.5 MB |
| 6 | Fathead minnows (PMC2679608) | three columns, figures | PMC | public domain | 1.1 MB |
| 7 | Why most published research findings are false (10.1371/journal.pmed.0020124) | three columns, boxes | PLOS | CC BY 4.0 | 0.3 MB |
| 8 | Why we need to rethink the diseases of affluence (10.1371/journal.pmed.0020104) | three columns | PLOS | CC BY 4.0 | 0.1 MB |
| 9 | Supersymmetry in the Seiberg-Witten Theory (2409.04811v1) | one column, footnotes | arXiv | CC BY 4.0 | 0.3 MB |
| 10 | Medium-induced parton splitting (2409.04806v1) | two columns, equations | arXiv | CC BY 4.0 | 0.7 MB |
| 11 | Operator Learning with Gaussian Processes (2409.04538v1) | dense maths, 10 figures, 3 tables | arXiv | CC BY 4.0 | 8.4 MB |
| 12 | Secure Integrated Sensing and Communication (2409.04619v1) | two columns, equations | arXiv | CC BY 4.0 | 0.3 MB |
| 13 | Glide-Symmetric Traveling-Wave Tube (2409.05238v1) | two columns, 12 figures | arXiv | CC BY 4.0 | 6.6 MB |
| 14 | Image Authenticity Detection (2409.04742v1) | two columns, 5 figures, 3 tables | arXiv | CC BY 4.0 | 6.4 MB |
| 15 | Asymptotics of Symmetric Polynomials (2409.04621v1) | dense maths, 68 pages | arXiv | CC BY 4.0 | 2.7 MB |
| 16 | Primes in Tuples of Linear Forms (2409.04705v1) | dense maths, footnotes possible | arXiv | CC BY 4.0 | 0.2 MB |

Licences:

- Papers 1 to 6 are from *Environmental Health Perspectives*, a US government journal. Europe PMC records them as `cc0`, and the
  journal's policy places its articles in the public domain unless noted otherwise. Single figures can have other owners.
- For arXiv, the licence is the one the authors chose, read from the arXiv metadata.

Download plan, after approval:

1. Get papers 1 to 6 from the open-access bucket of PubMed Central, with their XML (0.7 MB together). Get 7 and 8 from
   `journals.plos.org`, and the rest from `arxiv.org` with the official HTML where it exists. The PDFs are about 31 MB.
2. Store them in the git-ignored `.cache/corpus`. **No paper is committed.** `corpus.json` gets the link, licence and SHA-256.
3. Check the licence notice printed in each file, then the layout. Drop a paper if the notice disagrees.
4. If fewer than four papers have three columns, propose replacements. Reserves: PMC2721873, PMC2627869, PMC2679597.

Weak spot: only paper 9 is expected to be rich in footnotes. A law or history paper would be a useful addition.

## 4. Method

Three sets are kept apart, each with its own result file in `research/layout`:

| Set | Pages | Use | File |
|---|--:|---|---|
| Development | 11 | rules were tuned on it | `results_development.md` |
| Held-out | 41 | seen during the last milestone, one regression was fixed after it | `results_held_out.md` |
| **Evaluation** | **18** | **scored once, nothing tuned** | `results_evaluation.md` |

How the evaluation set was made:

1. A random generator with a fixed seed ordered the approved documents and drew one unused page from each. Patents, and one
   document without unused pages, were left out. 36 pages were drawn.
2. Going down that list, the pages with several columns, a footnote or a caption were taken, 18 in total.
3. The truth was written from page images and committed (`424869e`) before the engine's output for these pages was scored.
4. Old and new engine were then scored with the same checks.

Measures: order of all pairs of passages, neighbouring passages, sentences continued across columns, paragraphs in exactly one
block, notes and captions (separate block, right link), letters and digits compared with PyMuPDF, and `o200k_base` tokens.

Limits of this method:

- **The pages are new, but the documents are not.** Other pages of them were used while the rules were written. This is weaker
  evidence than new papers.
- 18 pages are a small sample. One page can change a result noticeably.
- One reader wrote the truth. One phrase turned out to be inside an image, so no engine can extract it. It costs both versions
  3 neighbouring and 13 other pairs. It was left in, because the truth was fixed beforehand.
- The PyMuPDF comparison counts characters. It does not show whether they are in the right place.

## 5. Accuracy

| Check | Evaluation, old | Evaluation, new | Held-out, old | Held-out, new |
|---|--:|--:|--:|--:|
| Reading order, all pairs | 1298 of 1312 | **1275** of 1312 | 1483 of 1509 | 1483 of 1509 |
| Reading order, neighbours | 171 of 175 | **169** of 175 | 289 of 297 | 289 of 297 |
| Continued across a column or float | 2 of 6 | 3 of 6 | 8 of 11 | 10 of 11 |
| Paragraphs in exactly one block | 42 of 64 | 48 of 64 | 39 of 50 | 44 of 50 |
| Footnotes in their own block | 4 of 9 | 5 of 9 | 10 of 13 | 11 of 13 |
| Footnotes linked correctly | 0 of 9 | 5 of 9 | 0 of 13 | 10 of 13 |
| Captions in their own block | 3 of 12 | 5 of 12 | 34 of 38 | 36 of 38 |
| Captions linked correctly | 0 of 12 | 9 of 12 | 0 of 37 | 36 of 37 |
| Sentences taken for captions | 0 of 1 | 0 of 1 | 0 of 7 | 0 of 7 |

The old engine has no links, so its zeros there are by construction.

- **Completeness:** both versions output 99.88 % of the letters and digits that PyMuPDF reads on the 18 pages. The largest
  gap is a running header, which is removed on purpose.
- **Against the official HTML of 9 papers:** 88.95 % of 5-word sequences found before, 89.11 % after. 7 papers are higher, none lower.
- **Tokens, 18 whole documents:** 697,396 before, 696,002 after (-0.20 %). Layout work does not save tokens.
- No page fell back to the raw text.

The evaluation results are lower than the held-out results for paragraphs, footnotes and captions. **The held-out numbers were
too optimistic for new pages.**

## 6. Remaining problems

New findings from the evaluation pages, not fixed:

1. **A table with inner columns under a two-column text** (IRS 527, p. 8). The table is split between the text columns, so half of it
   is read before the right column. The old engine kept the order of the PDF, which was nearly right.
2. **A caption that continues in the next column** (2405.06791, p. 3). The start of the caption moves behind the right column, away
   from its continuation. The order in the PDF was right.
3. **The end of a caption stays a separate paragraph** (4 pages). This happens with wide line spacing, or when the title has another
   font than the label. The link is still right in most cases.
4. **Paragraphs are split or merged** (16 of 64), mostly with wide line spacing, or when a new paragraph has only a small indent.
5. **Numbered notes in normal size below a table** (Federal Reserve H.4.1) are treated as a list and not linked. Nothing is lost.
   This is all 4 missed footnotes.

The limitations in `LAYOUT_REPORT.md`, section 7, also remain.

## 7. Review of ADR-014

**Status stays Proposed.** Question: are fixed rules reliable enough?

To see what the column step does by itself, it was switched off at run time, with everything else unchanged:

| Check | Set | With column step | Without |
|---|---|--:|--:|
| Reading order, all pairs | Development | 397 of 397 | 397 of 397 |
| | Held-out | 1483 of 1509 | 1483 of 1509 |
| | Evaluation | 1275 of 1312 | **1298** of 1312 |
| Continued across a column or float | Development | 9 of 11 | **10** of 11 |
| | Held-out | 10 of 11 | **11** of 11 |
| | Evaluation | 3 of 6 | **5** of 6 |
| Paragraphs in exactly one block | Development | **14** of 20 | 11 of 20 |
| | Held-out | **44** of 50 | 39 of 50 |
| | Evaluation | **48** of 64 | 45 of 64 |

Links are the same with and without it.

| Part of the decision | Evidence | Assessment |
|---|---|---|
| Links for notes and captions | No false captions. Misses stay in the text, unlinked | Reliable enough |
| Same result every time, no model | Tests pass on four platforms | Confirmed |
| Paragraphs | Better on all three sets | Useful, not solved |
| **Changing the order of columns** | No gain on any set, two pages worse | **Not justified by real pages yet** |

- Most real PDFs here already draw their text in reading order. The step can help only when a PDF does not. That case is
  covered by generated files, not by enough real ones.
- Moving a threshold by 20 % changed the score in 2 of 30 trials, both for the worse. The rules are not finely balanced. The errors
  come from page types the rules do not know.
- "A rule acts only on clear evidence" does not hold yet: on two pages the step replaced a better order.

**Recommendation:**

1. Do not accept ADR-014 now.
2. Run the approved papers through the frozen engine once, with the rules below.
3. Then either accept it, or change it so that the order of the PDF is kept unless it is clearly wrong. The current
   numbers favour the change. Any change needs new, unseen pages again.

Conditions for accepting, set before any paper is opened:

| Check on the new papers | Condition |
|---|---|
| Reading order, all pairs | at least 98 %, and not lower than without the column step |
| Pages with worse order than the old engine | at most 1 in 20 |
| Paragraphs in exactly one block | better than the old engine |
| Reported links that are wrong | at most 5 % |
| Letters and digits | at least 99.5 %, and every loss explained |

At least 30 pages from at least 10 papers, at least 8 of them with three columns. Pages are drawn at random, and the truth
is committed before scoring. The first result is kept whatever it is.

## 8. Not tested

Three-column papers, real documents on Linux or Windows, languages other than English, and time or memory in this round
(`LAYOUT_REPORT.md` has the last measurements).

## 9. Repeat it

```bash
python -m layout.run_benchmark --before /path/to/old/packages/core/src --set evaluation --repeats 0
```

Run it from `research/`. The evaluation pages have now been seen, so the next change to the rules needs new ones.
