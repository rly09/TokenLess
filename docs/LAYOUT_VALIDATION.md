# Layout Validation Report

Date: 2026-12-23. Branch: `feature/layout-intelligence`, not merged. Engine measured: commit `980d920`, code hash `174643f120794f87`.
The engine was not changed during this validation. `LAYOUT_REPORT.md` describes the feature itself.

## 1. Result

- **The frozen engine was scored once on 34 new pages of 17 papers. It misses 3 of the 5 conditions for ADR-014, so the decision
  stays Proposed** (section 8).
- **Reading order improved clearly on three-column pages**: 92.7 % to 99.1 % of pairs. Pages with one or two columns did not change.
- **Two three-column pages got worse.** There, parts of different sentences were joined into one. **Fixed afterwards**, but the fix is
  not validated yet, because it was made with these pages (end of section 8).
- **Paragraphs did not improve** (98 to 96 of 130). **Fixed afterwards**, and also not validated yet. Notes and captions are linked well: 72 links, none wrong.
- Tests pass on Linux x64, Linux arm64, Windows x64 and macOS arm64 (section 2).

Sections 4 to 7 describe the earlier round on 18 pages of the old corpus. They are kept as they were written before the new result.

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

## 3. Evaluation papers

**Status: downloaded and checked. 17 of 20 papers accepted, 3 excluded. The acceptance gate passes, so no reserve was needed.** Results are in section 8.

All 20 PDFs came from the approved official addresses, without a failure. The official XML (9 papers) and arXiv HTML (4 accepted
papers) came with them. PLOS refuses scripts for its XML, and NOAA offers none. The XML of TSEG turned out to be a Word file, so it is
not used. Everything is in the git-ignored `.cache/corpus/evaluation`. **No paper is in the repository.**

### Excluded

| # | Title | Reason |
|--:|---|---|
| 9 | [From Whaling to Tagging: The Evolution of North Atlantic Humpback Whale Research in the West Indies](https://spo.nmfs.noaa.gov/content/mfr/whaling-tagging-evolution-north-atlantic-humpback-whale-research-west-indies) | **Unclear.** The first author is with a university, not a federal agency. Neither the PDF nor its page states a licence |
| 14 | [Welcome to Hotel Helvetia! Friedrich Wüthrich's Illicit Mercenary Trade Network for the Dutch East Indies, 1858-1890](https://bmgn-lchr.nl/article/view/6978) | **Conflict.** The article page says CC BY 4.0, the PDF and the official XML say CC BY-NC 4.0 |
| 19 | [Enhancing Image Authenticity Detection: Swin Transformers and Color Frame Analysis for CGI vs. Real Images](https://arxiv.org/abs/2409.04742v1) | **Conflict.** arXiv says CC BY 4.0, the PDF prints an Elsevier notice with CC BY-NC-ND 4.0 |

Their files were deleted from the cache. Their hashes stay in the manifest.

### Licences

This is a reading of the published terms, not legal advice.

| # | Title and source | Licence | Evidence |
|--:|---|---|---|
| 1 | [Evaluation of Exposure to Arsenic in Residential Soil](https://pmc.ncbi.nlm.nih.gov/articles/PMC1314914/) | Public Domain Mark 1.0 | official XML: free of copyright. Nothing printed in the PDF |
| 2 | [Hypertension and Exposure to Noise near Airports (HYENA): Study Design and Noise Exposure Assessment](https://pmc.ncbi.nlm.nih.gov/articles/PMC1310905/) | Public Domain Mark 1.0 | official XML: free of copyright. Nothing printed in the PDF |
| 3 | [Model Development and Validation of Personal Exposure to Volatile Organic Compound Concentrations](https://pmc.ncbi.nlm.nih.gov/articles/PMC2790512/) | Public Domain Mark 1.0 | official XML: free of copyright. Nothing printed in the PDF |
| 4 | [Progression from Beryllium Exposure to Chronic Beryllium Disease: An Analytic Model](https://pmc.ncbi.nlm.nih.gov/articles/PMC2702415/) | Public Domain Mark 1.0 | official XML: free of copyright. Nothing printed in the PDF |
| 5 | [A Physiologically Based Pharmacokinetic Model for the Assessment of Infant Exposure to Persistent Organic Pollutants in Epidemiologic Studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC2661921/) | Public Domain Mark 1.0 | official XML: free of copyright. Nothing printed in the PDF |
| 6 | [Direct Effects, Compensation, and Recovery in Female Fathead Minnows Exposed to a Model Aromatase Inhibitor](https://pmc.ncbi.nlm.nih.gov/articles/PMC2679608/) | Public Domain Mark 1.0 | official XML: free of copyright. Nothing printed in the PDF |
| 7 | [Why Most Published Research Findings Are False](https://doi.org/10.1371/journal.pmed.0020124) | CC BY 4.0 | printed in the PDF; version from Crossref |
| 8 | [Why We Need to Rethink the Diseases of Affluence](https://doi.org/10.1371/journal.pmed.0020104) | CC BY 4.0 | printed in the PDF; version from Crossref |
| 10 | [Landings Composition of the Northeast U.S. Skate, Rajidae, Wing Fishery and the Effectiveness of Prohibited Species Regulations](https://spo.nmfs.noaa.gov/content/landings-composition-northeast-us-skate-rajidae-wing-fishery-and-effectiveness-prohibited) | public domain (US government) | NOAA policy; both authors are NOAA staff. Nothing printed in the PDF |
| 11 | [Interpersonal influences on decision-making capacity: a content analysis of court judgments](https://pmc.ncbi.nlm.nih.gov/articles/PMC10681350/) | CC BY 4.0 | printed in the PDF, and official XML |
| 12 | [Devolution after Empire](https://pmc.ncbi.nlm.nih.gov/articles/PMC13553206/) | CC BY 4.0 | printed in the PDF, and official XML |
| 13 | [An Analysis of the United States and United Kingdom Smallpox Epidemics (1901–5) – The Special Relationship that Tested Public Health Strategies for Disease Control](https://pmc.ncbi.nlm.nih.gov/articles/PMC6945217/) | CC BY 4.0 | printed in the PDF, and official XML |
| 15 | [The water supply of early modern Amsterdam: A drop in the bucket?](https://tseg.nl/article/view/8348) | CC BY 4.0 | article page. Nothing printed in the PDF |
| 16 | [Medium-induced parton splitting in expanding QCD matter](https://arxiv.org/abs/2409.04806v1) | CC BY 4.0 | arXiv page and HTML. Nothing printed in the PDF |
| 17 | [Operator Learning with Gaussian Processes](https://arxiv.org/abs/2409.04538v1) | CC BY 4.0 | arXiv page and HTML. Nothing printed in the PDF |
| 18 | [Wideband Glide-Symmetric Double-Corrugated Gap-Waveguide Traveling-Wave Tube for Millimeter Waves](https://arxiv.org/abs/2409.05238v1) | CC BY 4.0 | arXiv page and HTML. Nothing printed in the PDF |
| 20 | [Primes in Tuples of Linear Forms in Number Fields and Function Fields](https://arxiv.org/abs/2409.04705v1) | CC BY 4.0 | arXiv page and HTML. Nothing printed in the PDF |

- **Paper 10 has the weakest evidence**: a general policy and the authors' employer, but no statement on the paper itself. Without it,
  8 three-column papers remain, which is still enough.
- PubMed Central labels papers 1 to 6 as CC0, while their XML says public domain. Both allow the same use.
- Paper 15 shows two pictures credited to the Amsterdam city archive. They stay on this computer like all files.

### Layouts seen on the page images

Every page of the accepted papers was looked at. **No page is a scan.** No paper uses endnotes for its notes.

| # | Columns | Changes between pages | Notes | Tables and figures | Captions over several columns | Maths |
|--:|--:|---|---|---|---|---|
| 1 | 3 | page 1: title over the full width, abstract box over two columns; tables over two columns | table notes; author note at the foot of page 1; no numbered footnotes | 6 tables, 2 figures, inside or across two columns | yes | inline only |
| 2 | 3 | page 1: title over the full width, abstract box over two columns | table notes; author note on page 1; no numbered footnotes | 2 tables, 1 map | yes | 1 display equation, inline symbols |
| 3 | 3 | page 1: title over the full width, abstract box over two columns; page 4 is one table over the full width; pages 6 and 7 are part table | table notes; author note on page 1 | 2 large tables, one over two pages | yes | 9 display equations in columns |
| 4 | 3 | page 1: title over the full width, abstract box over two columns; correction box on page 5 | table notes; author note on page 1 | 3 tables, 4 figures | yes | inline only |
| 5 | 3 | page 1: title over the full width, abstract box over two columns; page 8 is a one-column erratum of 2013 | table notes; author note on page 1 | 2 tables, 5 figures, one repeated in the erratum | yes | 8 display equations, a table of equations |
| 6 | 3 | page 1: title over the full width, abstract box over two columns | notes under figures; author note on page 1 | 6 figures with panels | yes | inline only |
| 7 | 3 | page 1: title over the full width, summary box; page 4: box over two columns | no footnotes; numbered references at the end | 4 tables, 2 figures, 1 box | yes | inline formulas, tables of formulas |
| 8 | 3 | page 1: title over the full width; page 2: three short columns above a notice | no footnotes; 1 reference at the end | 1 photo | no | none |
| 10 | 3 | page 1: abstract over two columns at the foot; pages 2 to 5: figures and tables over two columns | a few numbered footnotes at the foot of columns | 2 tables, 4 figures | yes | inline only |
| 11 | 1 | no; tables on pages 7 to 9 and 18 are on landscape pages | numbered footnotes on almost every page of text | 2 tables, one over three landscape pages | no | none |
| 12 | 1 | no | numbered footnotes on every page | none | no | none |
| 13 | 1 | no; the table on page 21 is turned by 90 degrees | numbered footnotes on almost every page of text; lettered table notes | 3 tables, 8 figures; table captions below the table | no | inline only |
| 15 | 1 | no; page 22 is empty | numbered footnotes on most pages; some continue on the next page | 2 illustrations, 3 charts with the title above and the source below | no | none |
| 16 | 2 | page 1: title and abstract over the full width | 1 author footnote | 4 figures inside columns | no | dense display equations |
| 17 | 1 | no | a few numbered footnotes | 3 tables, 10 figures | no | dense display equations |
| 18 | 2 | page 1: title over the full width | unnumbered author note on page 1 | 1 table, 12 figures inside columns | no | a few display equations |
| 20 | 1 | no | 2 footnotes | none | no | dense display equations, theorems |

Differences from the expected layouts: papers 1 to 8 have no numbered footnotes, only notes under tables or an author note. Paper 4 has no
display equations. The figures of paper 16 stay inside the columns.

### Acceptance gate

| Condition | Found | Result |
|---|---|---|
| At least 8 papers with three columns | 9: papers 1 to 8 and 10 | passed |
| At least 3 papers with many footnotes | 4: papers 11, 12, 13, 15 | passed |
| Tables | 11 papers: 1 to 5, 7, 10, 11, 13, 17, 18 | passed |
| Figures | 13 papers: 1, 2, 4 to 8, 10, 13, 15 to 18 | passed |
| Display equations | 7 papers: 2, 3, 5, 16, 17, 18, 20 | passed |

### Evaluation pages

- **Selection:** `select_pages.py` draws two pages from every accepted paper with a fixed seed (20261224). Every page could be drawn, except
  the one empty page of paper 15. No page was replaced. This gives **34 pages from 17 papers, 18 of them with three columns**.
- **Truth:** written from the page images only, in `papers_checks.json`: 422 passages in reading order, 35 continuations across columns,
  130 paragraphs, 61 notes (4 of them under tables) and 15 captions.
- **Typing errors:** each phrase was looked up in the text that PyMuPDF reads. All were found. Phrases that also occur earlier on their page
  were replaced. The TokenLess engine was not used for this.
- **Frozen engine:** commit `980d920`, code hash `174643f120794f87`. The truth was committed (`d4a320c`) before the engine was run on any
  of these papers.
- **Separate from development:** none of the papers is in the old corpus. The benchmark reads them only with `--set papers`.

Weakness of the draw: it has only 15 captions, so results for captions will be less certain than those for reading order.

| # | Pages of the PDF |
|--:|---|
| 1 | 1, 4 |
| 2 | 4, 5 |
| 3 | 5, 9 |
| 4 | 1, 3 |
| 5 | 1, 3 |
| 6 | 1, 2 |
| 7 | 1, 2 |
| 8 | 1, 2 |
| 10 | 4, 7 |
| 11 | 20, 21 |
| 12 | 8, 18 |
| 13 | 5, 24 |
| 15 | 11, 14 |
| 16 | 3, 6 |
| 17 | 5, 15 |
| 18 | 5, 7 |
| 20 | 1, 10 |

### SHA-256 manifest

Of the PDFs. `evaluation_corpus.json` also has the addresses, and the hashes of the XML and HTML files.

| # | SHA-256 |
|--:|---|
| 1 | `07c07425d295a9c28535b3808e848501639b4fb66f3e6e91c3f9382f6dda9989` |
| 2 | `01203bc96cb5ca5b9ed125d38881ffc55cc978f1025676f795ad23309e27df74` |
| 3 | `904b5d72c1242e49998981fd2625edb0e720f346c4e3af4e02023df1b88759e0` |
| 4 | `73b8dfb4aecd0579bd4c7669703b94bb0d983efe6243d2c77e0fd315749f88bb` |
| 5 | `dd83e2a556a0300f55c0bc518d998746423c2d8ddf515a4722626bc3e77e6b19` |
| 6 | `bfef38a87e9056c9a5a0bfae28364e71494c9f330474ac205a85833810fbe9b4` |
| 7 | `ffc1005680cb620eec4c913437dfabbf311b535cfe16cbaeb2faec1f92afc362` |
| 8 | `d7cac6c79e6a7469d396260fee986a26d23f8ae594e5cc604f52ddfb2ae579cd` |
| 9 (excluded) | `5a4b8a887f52e82345085bf9c3b9a64ba0a9b652b3450d4708575662e6289457` |
| 10 | `9d0362d72b6ce9f0259ed4787ce7234554c4ffb9e8f0e8fbac74e3879db5e874` |
| 11 | `266cd6add7f40d68cb348b5a55a8649b0004b60c1903dc9782a35ab060dc7e1d` |
| 12 | `a41bf6fb453940ed27968c71b1eeefc7bf98ed447634cd8a51cf42b8d2ba4f80` |
| 13 | `99a5fd322f7717461f92aabfff31fe11248e4fb7ed1ba821ddb9b8e2a9897739` |
| 14 (excluded) | `cfba0151fbc2e55fd11615966467f74e2b67d6add28f1a436099a9994fecd4b6` |
| 15 | `065e9bc3e7e632196734467cc224bd6b8211e5d77358d14f3a2f56014d58fcf1` |
| 16 | `af4b8524147fa16aa7bca29e9b65f90e63d6687c48034d278166aa2781813d05` |
| 17 | `2c0efbd0a157449f6a389030ef4aa069aacead07ae8ba4dfbfeff4ab5c693e56` |
| 18 | `d0d41c04c26fe744235145356375d8717d0405f8cc91fe0be2fd8783fafd5245` |
| 19 (excluded) | `71641f0cd99b8ef09f84ddfd03504642c9e00493fb47113263a33cba06e8aebd` |
| 20 | `dd792cf7847fe83746976375680027577a7897ccdd1ad5a48ce15bb8cdba2012` |

`python scripts/fetch_corpus.py --manifest research/layout/evaluation_corpus.json --dir .cache/corpus/evaluation` downloads the accepted papers
again and checks every hash.

## 4. Method

This section is about the 18 evaluation pages from the old corpus. The new papers of section 3 are a fourth set, with results in section 8.
The first three sets are kept apart, each with its own result file in `research/layout`:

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

## 8. Result on the new papers

Run once on 2026-12-23, engine code `174643f120794f87`, against the old engine `66f912fa90e3a34f`. Full output: `results_papers.md`.

| Check | Old | New |
|---|--:|--:|
| Reading order, all pairs | 2441 of 2564 (95.2 %) | **2549** of 2564 (99.4 %) |
| Reading order, neighbours | 375 of 388 | 386 of 388 |
| Continued across a column or float | 19 of 35 | 29 of 35 |
| Paragraphs in exactly one block | **98** of 130 | 96 of 130 |
| Footnotes in their own block | 34 of 61 | 61 of 61 |
| Footnotes linked correctly | 0 of 61 | 58 of 61 |
| Captions linked correctly | 0 of 15 | 14 of 15 |
| Sentences taken for captions | 0 of 4 | 0 of 4 |
| Letters and digits | 99.08 % | 99.08 % |
| Tokens, 17 whole papers | 245,132 | 244,895 (-0.10 %) |

By number of columns, reading order of all pairs:

| Columns | Pages | Old | New |
|--:|--:|--:|--:|
| 1 | 12 | 553 of 553 | 553 of 553 |
| 2 | 4 | 319 of 319 | 319 of 319 |
| 3 | 18 | 1569 of 1692 | 1677 of 1692 |

### The conditions of section 7

| Condition | Result | |
|---|---|---|
| Order at least 98 %, and not lower than without the column step | 99.4 %. Without the step: 2339 of 2564 (91.2 %) | **met** |
| At most 1 in 20 pages with worse order than the old engine | 2 of 34, which is 1 in 17. 12 pages are better | **missed** |
| Paragraphs better than the old engine | 96 against 98 of 130 | **missed** |
| At most 5 % of reported links wrong | 0 of 72. Two more notes were found, but have no link | **met** |
| Letters at least 99.5 %, every loss explained | 99.08 % | **missed** |

**Three conditions are missed, so ADR-014 is not accepted.** The conditions were not changed after the result.

- **Letters:** 1272 of the 1343 missing letters are in running headers and footers, which both versions remove on purpose. Without them
  the value would be 99.95 %. The other 71 are mostly symbols in formulas. The condition did not allow for headers, which
  was a mistake when it was written. It still counts as missed.
- **Pages:** one worse page fewer would have met the condition. The kind of error on these pages matters more than the count.

### What went wrong

1. **A float beside a column cuts that column** (paper 4, p. 3, and paper 7, p. 2). A figure or table covers two columns, and the third column
   runs past its edge. The engine cuts all columns at that height. The rest of the third column is then read in the wrong place, and
   **its text is joined to the end of an unrelated sentence**. No words are lost, but the text reads as if it were continuous. The
   old engine had the order of paper 7, p. 2 right.
2. **Paragraphs are merged** when only a small indent separates them. This explains most of the 34 misses, in papers 7, 8, 10, 12, 13 and 16.
3. **Sentences broken by a box, a pull quote or a note** (papers 7 and 8, p. 1) are no longer joined, although the order is right.
4. **Notes:** a marker directly after a year (paper 15, p. 14), and two notes under one table (paper 1, p. 4), are not linked.
5. **A caption without a label** ("Figure 1" and so on) is not found (paper 8, p. 1).

### The column step

| Check | With the step | Without |
|---|--:|--:|
| Reading order, all pairs | **2549** | 2339 of 2564 |
| Continued across a column or float | 29 | **35** of 35 |
| Paragraphs in exactly one block | 96 | **97** of 130 |

The step changed the order score on 8 pages: 6 better, 2 worse. **This corrects the earlier finding of no benefit.** The order in the PDF can be
badly wrong on the first page of three-column papers. The evidence is narrow, though: all 6 pages are first pages, 4 from *Environmental
Health Perspectives* and 2 from *PLoS Medicine*.

### Recommendation

1. Keep the column step, and do not accept ADR-014 yet.
2. Fix problem 1 first: a float may only divide the columns that it covers. **Done, see below.**
3. Then improve paragraphs with small indents. **Done, see below.**
4. **These 34 pages have now been seen.** They can guide the fixes, but not judge them. That needs new pages again, and new papers would be
   better. The condition for letters should then leave out running headers, fixed before the pages are drawn.

### After the result: the column cut (optimizer 0.0.3)

The fix was developed with these 34 pages, so **these numbers show that the known errors are gone. They do not validate the engine**, and they do
not change the table of conditions above. `results_papers.md` still holds the first result.

What changed in `reading_order.py`:

- Text that runs on beside a figure or table stays in one piece. One single row does not count, because it can be a page footer.
- Gutters are searched a second time without wide captions and table cells, which had hidden the gutter next to them.

| Check, same 34 pages | First result | After the fix |
|---|--:|--:|
| Reading order, all pairs | 2549 | 2564 of 2564 |
| Reading order, neighbours | 386 | 388 of 388 |
| Continued across a column or float | 29 | 30 of 35 |
| Paragraphs in exactly one block | 96 | 98 of 130 |
| Pages with worse order than the old engine | 2 | 0 |

- Notes and captions did not change, and neither did any score of the three older page sets.
- All 2330 pages of both corpora were compared. The text of 8 pages changed, all in three-column papers. Those 8 were compared with
  the page image, and the order of the text is better on each.
- `optimize` takes about 7 % longer on the 17 papers.
- One sentence that was joined before is not joined now (paper 1, p. 4): three tables stand between its halves. The order is right.
- Problems 3 to 5 remain. On 4 pages, fewer sentences are joined than with the old engine.

### After the result: paragraphs (optimizer 0.0.4)

This fix too was developed with pages that had been seen. **It does not validate the engine.**

Cause: the parser starts a paragraph only at an indent of more than 1 em. Many journals indent by 0.7 to 1 em. In *PLoS Medicine*, bold
headings were also joined to the text below them.

`split_paragraphs` in `paragraphs.py` now divides a block before a small indent if **all** of this holds: the line before ends a sentence,
the line does not begin in lower case, it is full, the next line returns to the margin, and most lines of the block stand at the margin. The last
condition keeps lists with hanging indents whole. A larger bold heading of up to three lines is separated from its text.

| Paragraphs in exactly one block | First result | Now |
|---|--:|--:|
| New papers (34 pages) | 96 of 130 (old engine: 98) | 125 of 130 |
| Evaluation pages | 48 | 55 of 64 |
| Held-out pages | 44 | 48 of 50 |
| Development pages | 14 | 16 of 20 |

- No other score changed on any of the four sets.
- On all 2330 pages, 155 pages changed and more than 350 paragraph breaks were added. About 140 of them were read, not all. One is
  doubtful: in the index of IRS Publication 527, an entry is separated from its heading. On 6 pages text also moved: a paragraph after a
  figure now follows the figure, and notes stay together.
- `optimize` is not slower than before this change.
- 5 paragraphs are still missed on the new papers. One is divided at lines with raised and lowered characters, one ends at a bullet, one at an
  equation, one follows an e-mail address without a full stop, and one begins with a line that is too short to count as full.

### After the result: headings (optimizer 0.0.5)

This fix too was developed with documents that had been seen. **It does not validate the engine.**

Cause: a font size used mostly in long blocks counts as a second size of body text, and `analyse_style` then took no headings from it. In
the Federal Register document, the bold titles have the size of the text of the rules. In IRS Publication 15-T, long titles counted as long blocks.

Now bold text does not count as evidence of body text, and in a size that running text has too, a block of up to three lines is a heading if
all of it is bold.

- On the 71 PDFs, 17 headings were added in three documents: 13 in the Federal Register document, 3 in Publication 15-T and 1 in arXiv 1902.05497.
  All 17 were read, and are headings. None was lost, and the text of the output is the same. Levels changed in these three and in the GDP release.
- Compared with the engine before the layout work, the headings of these two documents that are still missing are lines of body text that it had
  wrongly marked, and labels such as "ACTION: Final rule.", of which only the first word is bold.
- A title in the size of running text that is not bold is still not recognised.

## 9. Not tested

Three-column papers of publishers other than the three here, real documents on Linux or Windows, languages other than English, and time or memory in this round
(`LAYOUT_REPORT.md` has the last measurements).

## 10. Repeat it

```bash
python -m layout.run_benchmark --before /path/to/old/packages/core/src --set evaluation --repeats 0
```

Run it from `research/`. The evaluation pages have now been seen, so the next change to the rules needs new ones.
`--set papers` repeats section 8.
