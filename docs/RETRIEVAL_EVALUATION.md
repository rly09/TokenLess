# Retrieval Evaluation

Measured on 2026-12-23 on an Apple silicon Mac, Python 3.15. Tokens: `tiktoken` 0.14.0, `o200k_base`, text only.

## 1. Result

92 questions on 16 PDFs that were not used for tuning, with a budget of 2,000 tokens for the complete prompt:

| Method | Evidence in the context | Mean prompt | Fewer tokens than the full text |
|---|---|---|---|
| A. Full extracted text | 100 % | 48,988 | |
| B. Truncation | 13 % | 1,984 | 91.7 % |
| C. BM25 | 91.3 % [87, 96] | 1,906 | 92.0 % |
| D. Semantic (bge-small) | 89.1 % [82, 95] (first published: 88.0 %) | 1,923 | 91.9 % |
| E. Hybrid (BM25 + bge-small) | **98.9 % [97, 100]** (first published: 97.8 %) | 1,927 | 91.9 % |

**Scoring correction.** One of the 92 questions was scored wrongly. The passages did not change. Section 10 explains it.
Sections 4 to 7 keep the numbers as first published.

- Reductions are means over questions. They depend on length: 80 % for a paper of 9,700 tokens, 99 % for a tax guide
  of 143,000.
- Hybrid was better than BM25 on 7 questions and worse on none: +7.6 points [+3, +12]. First published: 6 questions, +6.5
  points [+2, +11].
- **Not measured: answers.** No language model was called. The evaluation is prepared (`ANSWER_QUALITY_EVALUATION.md`). "Evidence in the context" means that the passage with the
  answer is there, not that a model answers correctly.
- **Not measured: provider bills.** The full text is our extraction, not what a platform makes of an uploaded PDF.
  Prompt caching can make a repeated full document much cheaper, and it is not included.

## 2. Questions

`research/retrieval/questions.jsonl`: 143 questions on 25 public documents (tax guides, financial reports, law,
statistics, standards, papers in several fields, scans with OCR text from 1947 and 1950).

| Split | Documents | Answerable | Unanswerable |
|---|---|---|---|
| Development | 9 | 37 | 6 |
| Test | 16 | 92 | 8 |

- **Pages were drawn at random** with a fixed seed, and questions were written from them before any ranking was seen.
- **Evidence** is a short anchor on a page. A question can need several, and an anchor can have alternatives on other
  pages. Every anchor was checked by program in the text of an independent parser (PyMuPDF).
- An anchor that our extraction loses counts as a miss. None was lost.
- 22 questions use other words than the document on purpose, because plain questions favour BM25.
- **The questions were written and checked by an AI agent (Claude), not by a person.** A person should check a sample
  before the numbers are published.
- 10 of the test documents were in the corpus for parser development, and some papers in the layout evaluation. The
  extraction was not changed for this work. One test document, `irs-p527`, was used to try the CLI with another
  question.

## 3. Tuning

Only on the development split. The BM25 settings `k1` and `b` made no clear difference and stay at 1.2 and 0.75.
`selection.min_relevance` went from 0.4 to 0.2: BM25 coverage rose from 92 % to 97 % at 2,000 tokens and from 95 %
to 100 % at 4,000, for longer prompts. After that the test split was run once. The engine was not changed afterwards.

## 4. Ranking on the test split

Recall@K is the share of evidence in the first K chunks. Brackets are 95 % bootstrap intervals over documents.

| Method | R@1 | R@3 | R@5 | R@10 | R@20 | P@5 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| BM25 | 0.668 | 0.837 | 0.902 [0.85, 0.96] | 0.924 | 0.967 | 0.224 | 0.759 | 0.778 |
| Semantic, bge-small | 0.598 | 0.783 | 0.880 [0.83, 0.94] | 0.913 | 0.978 | 0.230 | 0.716 | 0.745 |
| Semantic, MiniLM | 0.467 | 0.707 | 0.848 [0.76, 0.93] | 0.891 | 0.946 | 0.213 | 0.617 | 0.658 |
| Hybrid, bge-small | 0.674 | 0.837 | 0.967 [0.93, 1.00] | 0.978 | 0.989 | 0.243 | 0.779 | 0.812 |
| Hybrid, MiniLM | 0.587 | 0.848 | 0.891 [0.83, 0.95] | 0.967 | 0.989 | 0.228 | 0.730 | 0.766 |

Precision is a lower bound: most questions have one marked passage, so P@5 can hardly exceed 0.2 to 0.4, and useful
passages without a mark count as wrong.

## 5. Budgets on the test split

| Evidence in the context | 1,000 | 2,000 | 4,000 |
|---|---|---|---|
| Truncation | 5.4 % | 13.0 % | 21.7 % |
| BM25 | 81.5 % | 91.3 % | 94.6 % |
| Semantic, bge-small | 78.3 % | 88.0 % | 92.4 % |
| Semantic, MiniLM | 68.5 % | 88.0 % | 91.3 % |
| Hybrid, bge-small | 83.7 % | 97.8 % | 97.8 % |
| Hybrid, MiniLM | 84.8 % | 91.3 % | 95.7 % |

At 1,000 tokens hybrid is not clearly better than BM25 (+2.2 points [-4, +9]). At 4,000 the difference is +3.3 points
[0, +7]. No prompt exceeded its budget.

By type at 2,000 tokens, hybrid with bge-small missed 1 of 18 paraphrased and 1 of 12 table questions, and none of the
28 numeric, 8 negation and 7 exception questions. BM25 missed 5 paraphrased, 2 table and 1 numeric. The groups are
small.

**Citations.** 98.1 % of the passages that hybrid sent at 2,000 tokens were confirmed on the cited page by the
independent parser. The rest was examined for BM25, over all 100
questions: of 3,917 passages, 82 were not confirmed. In 73 no page fits better; a sample was formulas and tables that
the parsers read differently. In 9 another page fits better. Those are 4 distinct passages, 3 of them repeated table
headers, and all 4 are on the cited page.

**Unanswerable questions.** Hybrid warned on 6 of 8, and wrongly on 11 of 92 answerable ones. BM25: 4 of 8 and 7 of
92. This is a hint, not a reliable test.

## 6. Cost

| Step | Time |
|---|---|
| First index: 49, 37 and 113 pages | 1.8, 2.9 and 9.1 s |
| Opening an existing index | 0.01 to 0.02 s |
| Vectors, once per document: 49 and 37 pages | bge-small 20 and 24 s, MiniLM 10 and 12 s |
| Ranking, median | BM25 0.3 ms, hybrid 47 ms |
| Complete context at 2,000 tokens, median | BM25 15 ms, hybrid 65 ms |

Query times were measured with four documents running at once, so a quiet computer is faster. An index with the vectors
of both models takes 0.4 to 4.8 MB.

## 7. Against the proposed quality gate

The gate in `TOKEN_BENCHMARKING.md`, section 9, is a proposal that nobody has approved yet.

| Condition | Result |
|---|---|
| 95 % recall at the default budget (2,000) | Hybrid with bge-small: met (97.8 %; the interval reaches down to 95 %). BM25: missed |
| 100 questions, 5 categories | 92 on the test split, 129 with development. Not met on test alone |
| No drop on numbers, units, negations, exceptions | Hybrid: evidence complete. Answers not measured |
| Answers within 2 points of the full text | **Not measured** |

## 8. Known limitations

1. `partial` is reported for 91 of 92 test questions. The low relevance cut, chosen for recall, counts many weak chunks
   as relevant. The status is honest but tells the user little.
2. Prompts fill the budget. Only 18 % of the selected chunks contain marked evidence. A better cut could save more.
3. Corrected: this said that an IRS rate table was never found. That was an error of the scoring, not of the search
   (section 10). Large numeric tables remain a small sample: 12 questions.
4. English only: the stemmer, stop words and both models. Other languages are untested.
5. Questions about a whole document ("summarize", "how many times") do not suit passage retrieval. None was tested.
6. The numpy encoder agrees with PyTorch within rounding. The tokenizer differs in two rare cases
   (`EMBEDDING_VALIDATION.md`).
7. A chunk with several long footnotes can exceed `max_chars` (up to about 5,100 characters seen).
8. Scanned pages without text are not searched. The result names them.
9. Measured on one computer with one tokenizer.

## 9. Repeat

```bash
cd research && ../.venv/bin/python -m retrieval.benchmark --split test
```

It needs the corpus, both models, the tokenizer and PyMuPDF (`requirements-comparison.lock`). Six of the test papers
come from the separate layout evaluation corpus (`research/layout/evaluation_corpus.json`). Complete results:
`research/retrieval/results/`. Paired differences: `python -m retrieval.analyze test`. The corrected scoring is the default and
writes `test-corrected`. `--original-scoring` gives the first published numbers.

## 10. Scoring correction

**The error.** Question `irs-p946-04` asks for the rate in year 1 with a 5-year recovery period. Its anchor was the text of the
table row as one parser reads it. The engine writes the same table as Markdown with other columns in the row, so the
right passage counted as a miss.

**The check.** The positions of the words in the PDF, read with PyMuPDF, put 10.0 % in the row of year 1 under the column 5. The
page image shows the same.

**The correction.** `evidence_corrections.json` adds one alternative anchor. It needs the row *and* the table header in the same
passage, so a number without its column does not count. Corrections can only add alternatives, and
`questions.jsonl` is unchanged. No other question was changed, and nothing in the search was changed.

| Evidence in the context, first published → corrected | 1,000 | 2,000 | 4,000 |
|---|---|---|---|
| BM25 | 81.5 % | 91.3 % | 94.6 → 95.7 % |
| Semantic, bge-small | 78.3 % | 88.0 → 89.1 % | 92.4 → 93.5 % |
| Semantic, MiniLM | 68.5 % | 88.0 % | 91.3 % |
| Hybrid, bge-small | 83.7 → 84.8 % | 97.8 → 98.9 % | 97.8 → 98.9 % |
| Hybrid, MiniLM | 84.8 % | 91.3 → 92.4 % | 95.7 → 96.7 % |

The correction was made after the test results were known, and it helps. That is why both numbers are given.

## 11. Can the engine tell that there is no answer?

Not reliably. Measured on development questions only, with 30 new unanswerable ones that are close to the topic of their
document (`python -m retrieval.confidence`):

| Method | Old unanswerable, warned | New unanswerable, warned | Answerable, warned |
|---|---|---|---|
| BM25 | 4 of 6 | 14 of 30 | 4 of 37 |
| Semantic | 6 of 6 | 24 of 30 | 5 of 37 |
| Hybrid | 6 of 6 | 19 of 30 | 4 of 37 |

The best similarity of a chunk separates the two groups no better than the present signal (0.77 against 0.81 for hybrid, where
0.5 is chance). So the threshold was not changed. The result now also names the words of the question that are missing from the context.
