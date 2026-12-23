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

**Status: waiting for approval. No paper was downloaded or opened.** Only catalogue records, landing pages, journal rules and file
sizes were read, on 2026-12-23. The list has 20 papers. None of them is in the present corpus.

**Layouts are expectations.** No source was found that states the number of columns of these journals, so "three columns" comes from
general knowledge of them. It is confirmed or rejected on the first page image, before a paper counts (step 4 of the plan).

### Expected three columns (10)

| # | Title and source | Licence | Expected layout | Why included | PDF |
|--:|---|---|---|---|--:|
| 1 | [Evaluation of Exposure to Arsenic in Residential Soil](https://pmc.ncbi.nlm.nih.gov/articles/PMC1314914/) | CC0 | three columns, tables | plain case, small tables | 0.3 MB |
| 2 | [Hypertension and Exposure to Noise near Airports (HYENA): Study Design and Noise Exposure Assessment](https://pmc.ncbi.nlm.nih.gov/articles/PMC1310905/) | CC0 | three columns, figures | captions beside columns | 0.8 MB |
| 3 | [Model Development and Validation of Personal Exposure to Volatile Organic Compound Concentrations](https://pmc.ncbi.nlm.nih.gov/articles/PMC2790512/) | CC0 | three columns, wide tables | tables that cross columns | 1.4 MB |
| 4 | [Progression from Beryllium Exposure to Chronic Beryllium Disease: An Analytic Model](https://pmc.ncbi.nlm.nih.gov/articles/PMC2702415/) | CC0 | three columns, figures, equations | model and figures together | 0.6 MB |
| 5 | [A Physiologically Based Pharmacokinetic Model for the Assessment of Infant Exposure to Persistent Organic Pollutants in Epidemiologic Studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC2661921/) | CC0 | three columns, equations | equations in narrow columns | 0.5 MB |
| 6 | [Direct Effects, Compensation, and Recovery in Female Fathead Minnows Exposed to a Model Aromatase Inhibitor](https://pmc.ncbi.nlm.nih.gov/articles/PMC2679608/) | CC0 | three columns, figures with panels | long captions | 1.2 MB |
| 7 | [Why Most Published Research Findings Are False](https://doi.org/10.1371/journal.pmed.0020124) | CC BY 4.0 | three columns, boxes, tables, equations | boxes inside the text | 0.3 MB |
| 8 | [Why We Need to Rethink the Diseases of Affluence](https://doi.org/10.1371/journal.pmed.0020104) | CC BY 4.0 | three columns, short essay | mixed widths on few pages | 0.1 MB |
| 9 | [From Whaling to Tagging: The Evolution of North Atlantic Humpback Whale Research in the West Indies](https://spo.nmfs.noaa.gov/content/mfr/whaling-tagging-evolution-north-atlantic-humpback-whale-research-west-indies) | public domain (US government) | three columns, footnotes, maps | history; footnotes in columns | 2.6 MB |
| 10 | [Landings Composition of the Northeast U.S. Skate, Rajidae, Wing Fishery and the Effectiveness of Prohibited Species Regulations](https://spo.nmfs.noaa.gov/content/landings-composition-northeast-us-skate-rajidae-wing-fishery-and-effectiveness-prohibited) | public domain (US government) | three columns, footnotes, tables | footnotes and tables in columns | 1.0 MB |

1 to 6 are from *Environmental Health Perspectives*, 7 and 8 from *PLoS Medicine*, 9 and 10 from *Marine Fisheries Review* (NOAA).

### Footnote-heavy law and history (5)

| # | Title and source | Licence | Expected layout | Why included | PDF |
|--:|---|---|---|---|--:|
| 11 | [Interpersonal influences on decision-making capacity: a content analysis of court judgments](https://pmc.ncbi.nlm.nih.gov/articles/PMC10681350/), *Medical Law Review* | CC BY | one column, many footnotes, tables | law with tables, 30 pages | 0.4 MB |
| 12 | [Devolution after Empire](https://pmc.ncbi.nlm.nih.gov/articles/PMC13553206/), *Oxford Journal of Legal Studies* | CC BY | one column, long footnotes | legal citations, 29 pages | 0.3 MB |
| 13 | [An Analysis of the United States and United Kingdom Smallpox Epidemics (1901–5) – The Special Relationship that Tested Public Health Strategies for Disease Control](https://pmc.ncbi.nlm.nih.gov/articles/PMC6945217/), *Medical History* | CC BY | one column, footnotes, tables, figures | notes, tables and captions together, 31 pages | 0.9 MB |
| 14 | [Welcome to Hotel Helvetia! Friedrich Wüthrich's Illicit Mercenary Trade Network for the Dutch East Indies, 1858-1890](https://bmgn-lchr.nl/article/view/6978), *BMGN* | CC BY 4.0 | designed pages, footnotes, pictures | unusual design, 26 pages | not stated |
| 15 | [The water supply of early modern Amsterdam: A drop in the bucket?](https://tseg.nl/article/view/8348), *TSEG* | CC BY 4.0 | one column, footnotes | social and economic history, 21 pages | not stated |

The author rules of [TSEG](https://tseg.nl/author-guidelines) and
[BMGN](https://platform.openjournals.nl/index.php/bmgn/libraryFiles/downloadPublic/8) require numbered footnotes. For 11 to 13,
footnotes are expected from the field and journal, but not confirmed: they could also be printed as endnotes.

### arXiv, kept for variety (5 of 8)

| # | Title and source | Licence | Expected layout | Why included | PDF |
|--:|---|---|---|---|--:|
| 16 | [Medium-induced parton splitting in expanding QCD matter](https://arxiv.org/abs/2409.04806v1) | CC BY 4.0 | two columns, equations, 4 figures | equations across columns | 0.7 MB |
| 17 | [Operator Learning with Gaussian Processes](https://arxiv.org/abs/2409.04538v1) | CC BY 4.0 | one column, dense maths, 10 figures, 3 tables | all kinds of floats in one paper | 8.4 MB |
| 18 | [Wideband Glide-Symmetric Double-Corrugated Gap-Waveguide Traveling-Wave Tube for Millimeter Waves](https://arxiv.org/abs/2409.05238v1) | CC BY 4.0 | two columns, 12 figures | many captions on 7 pages | 6.6 MB |
| 19 | [Enhancing Image Authenticity Detection: Swin Transformers and Color Frame Analysis for CGI vs. Real Images](https://arxiv.org/abs/2409.04742v1) | CC BY 4.0 | two columns, 5 figures, 3 tables | tables inside columns | 6.4 MB |
| 20 | [Primes in Tuples of Linear Forms in Number Fields and Function Fields](https://arxiv.org/abs/2409.04705v1) | CC BY 4.0 | one column, theorems | pure mathematics | 0.2 MB |

Left out: *Asymptotics of Symmetric Polynomials* (2409.04621v1) repeats 17 and 20, *Low-latency Secure Integrated Sensing and
Communication* (2409.04619v1) repeats 16 and 18, and *Supersymmetry in the Seiberg-Witten Theory* (2409.04811v1) was there for its
footnotes, which 11 to 15 now cover better.

### Exact download addresses

| Papers | Address of the PDF |
|---|---|
| 1 to 6, 11 to 13 | `https://pmc-oa-opendata.s3.amazonaws.com/<ID>.1/<ID>.1.pdf`, with the PMC number as `<ID>` and `.xml` for the XML |
| 7, 8 | `https://journals.plos.org/plosmedicine/article/file?id=<DOI>&type=printable` |
| 9 | `https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/mfr7922.pdf` |
| 10 | `https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/mfr7741.pdf` |
| 14 | `https://bmgn-lchr.nl/article/download/6978/7504` |
| 15 | `https://tseg.nl/article/download/8348/8986` |
| 16 to 20 | `https://arxiv.org/pdf/<number>` with the version, as in the links above |

Each address answered a request for its headers. The PMC web pages linked above refuse scripts but open in a browser, so the files
come only from the open-access collection.

### Coverage

All entries are expected, see above.

| Feature | Papers |
|---|---|
| Three columns | 1 to 10 |
| Two columns | 16, 18, 19 |
| Footnotes | 9 to 15 |
| Tables | 1, 3, 7, 10, 11, 13, 17, 19 |
| Figures with captions | 2, 4, 6, 9, 13, 14, 16 to 19 |
| Equations | 4, 5, 7, 16, 17, 20 |
| Mixed widths on a page | 3, 7, 8, 10, 16, 18 |

Reserves: PMC2721873, PMC2627869 and PMC2679597 (*Environmental Health Perspectives*, CC0),
[Public Health in a Federation](https://pmc.ncbi.nlm.nih.gov/articles/PMC9383459/) (CC BY) and
[Java on the Way Around the World](https://bmgn-lchr.nl/article/view/6980) (CC BY 4.0).

### Licence and access check

This is a reading of the published terms, not legal advice.

| Source | Where the licence is stated | Scripted download |
|---|---|---|
| PubMed Central, 1 to 6 and 11 to 13 | per paper, in the record of the open-access collection | offered for this purpose |
| PLOS, 7 and 8 | per paper, in Crossref | allowed by `robots.txt`, 30 seconds between requests |
| NOAA, 9 and 10 | general [NOAA Fisheries policy](https://www.fisheries.noaa.gov/disclaimer): public unless noted otherwise. No statement on the papers' own pages | allowed by `robots.txt` |
| BMGN and TSEG, 14 and 15 | per paper, on the landing page | allowed by `robots.txt` |
| arXiv, 16 to 20 | per paper, in the arXiv metadata | allowed by `robots.txt`, 15 seconds between requests |

- These licences allow copying and local evaluation. CC BY asks for credit when a paper is shared, and nothing here is shared.
- Single pictures can have other owners, mainly in 14 and in government papers. The files stay on this computer for that reason too.
- 9 and 10 have the weakest evidence. If a file names another copyright holder, it is dropped.
- *German Law Journal* and *Utrecht Law Review* have fitting CC BY papers, but their `robots.txt` did not allow our script to
  fetch the PDFs. They were left out.

### Download plan, after approval

1. Download only the 20 papers above: about 33 MB, plus 14 and 15, whose servers do not state a size. For 1 to 6 and 11 to 13 also take
   the XML (1.2 MB together), and for arXiv the official HTML where it exists. They help to check the text.
2. Store everything in the git-ignored `.cache/corpus`. **No paper is committed.** `corpus.json` gets title, link, licence and SHA-256.
3. Check the licence notice printed in each file. Drop the paper if it disagrees with this list.
4. Look at page images only, and record the real number of columns and the kind of notes. **At least 8 papers must really have three
   columns, and at least 3 must have many footnotes.** Otherwise stop and propose replacements. Reserves need no new search, but
   using one is reported.
5. Commit the page choice and the truth before the engine sees any of these files. The engine stays frozen, and nothing is tuned on them.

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
