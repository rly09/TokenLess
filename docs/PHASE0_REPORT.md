# Phase 0 Feasibility Report

Date: 2026-12-22. Full tables: [`research/phase0/results/phase0.md`](../research/phase0/results/phase0.md).

## Conclusions

1. **Cleanup improves quality more than it saves tokens.** On six real Bash manuals and papers
   (265 pages), Markdown used 0.8% to 6.6% fewer tokens than raw extracted text.
2. **Structure can cost tokens.** The table-heavy fixture grew by 2.7%, because delimiters keep
   values attached to their columns. That is the right trade under the project's priorities.
3. **Only furniture-heavy documents gain noticeably.** Lecture slides fell 14.3%, mostly from
   removing repeated headers and footers.
4. **Large savings must come from somewhere else:** retrieval (Phase 2), or avoiding provider page
   images where visual content is not needed. Neither has been measured.
5. PyMuPDF text extraction is good enough for Phase 1 on digital PDFs, with the limits below.

These percentages describe text under one tokenizer. They are not PDF-upload or billing savings.

## Method

Stages: raw extracted text, normalized text, Markdown. All are counted with
`tiktoken-0.14.0/o200k_base` (the mapping for `gpt-5`). The raw baseline has no page markers, but
the optimized output includes them, so the comparison is slightly unfavorable to TokenLess.

- **Fixtures:** eight generated PDFs (35 pages) with ground truth: research paper, slides, tables,
  equations, interleaved columns, a clean control, repeated text that must *not* be removed, and
  mixed scanned/rotated pages. The text is synthetic, so read their token results as mechanism
  checks, not market evidence.
- **Real documents:** the Bash PDFs that ship with macOS. They are not redistributed here.
  Reproduce with `--corpus /usr/share/doc/bash`, which adds one more file, `bashbug.pdf`.
- **Independent check:** the same manuals exist as HTML that never passed through a PDF.

## Fidelity results

| Check | Raw extraction | Markdown |
|---|--:|--:|
| Paragraphs intact, two-column paper | 71.7% | 100% |
| Paragraphs intact, interleaved columns | 0% | 100% |
| Equation strings with exponents and indices | 0% | 100% |
| Table rows kept on one line | 0% | 100% |
| Critical facts (negations, amounts, warnings) in other fixtures | 100% | 100% |
| Word recall against HTML, `bash` manual | 96.04% | 98.61% |
| Word recall against HTML, `bashref` manual | 90.72% | 92.57% |

HTML recall cannot reach 100%, because the HTML and PDF versions differ in content.

A trivial "collapse all whitespace" baseline uses fewer tokens than our Markdown on 6 of the 14
documents (4 of 8 fixtures, 2 of 6 real). It also destroys paragraphs, tables, code and page references. This is
another sign that cleanup is a quality feature first.

## Safeguards built

- Each page must satisfy *source + inserted - removed = output* for every non-space character.
  Otherwise the page falls back to raw text. No benchmarked page needed the fallback.
- Headers and footers are removed only with evidence from repetition, position, page-number
  progression and spacing. One copy is kept.
- A hyphen at a line break is removed only if the joined word appears elsewhere in the document.
- A table is used only if its cells contain exactly the characters found in its area.

Testing found and fixed three defects: repeated lines could vouch for each other's removal, short
command lines were merged, and ligatures hid evidence for rejoining words.

## Performance

Apple silicon, Python 3.15. The 158-page manual took about 2.5 s to extract and 0.3 s to optimize.
Peak memory for the full benchmark process was 180 MB.

## Provider PDF processing (documentation only)

No provider request was made, so there are **no provider measurements** in this report.

| Provider | What the documentation says | Checked |
|---|---|---|
| Anthropic | Each page is sent as an image *and* as extracted text. At most 1,568 visual tokens per page, plus text that typically uses 1,500-3,000 tokens per page. | [PDF support](https://platform.claude.com/docs/en/build-with-claude/pdf-support), read in full |
| OpenAI | Vision-capable models receive extracted text *and* page images; `detail` controls the images. | [File inputs](https://developers.openai.com/api/docs/guides/file-inputs), search summary only |
| Google | Gemini 3 lists 560 tokens per PDF page by default. Whether embedded text is charged was not confirmed. | [Media resolution](https://ai.google.dev/gemini-api/docs/media-resolution), search summary only |

So, for API use, replacing a PDF upload with text may avoid the image share. It also removes
charts, figures and layout from the model's view. Chat apps may behave differently from APIs.
The measurement protocol is in `TOKEN_BENCHMARKING.md`, section 10.

## Known limitations

- Scanned pages are detected and reported, not read. Text inside images is not extracted.
- Three or more columns keep the PDF's internal order, which may be wrong.
- Some hyphenated line breaks stay hyphenated ("cali-bration") when evidence is missing.
- Extraction can be wrong without warning: in one real manual MuPDF drops the space in "off the",
  and in one probe it returned wrong letters for Symbol-font text.
- Unruled tables keep their rows, but headers are not identified. Merged cells become empty cells.
- Exponents inside ruled tables are not marked.
- Paragraphs are not joined across pages, to keep page references exact.
- Only English, left-to-right text has been tested.
- The corpus is small and has no real LaTeX paper, financial filing or scanned lecture. The
  synthetic fixtures were partly generated and rendered with the same PDF library that parses them.
