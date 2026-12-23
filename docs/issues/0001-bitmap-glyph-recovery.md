# 0001: Recover maths letters from bitmap fonts

- Status: open. Investigated on 2026-12-23; nothing has been implemented.
- Type: known information loss, accepted in ADR-008 as exception 1
- Blocks: nothing. The loss is visible as U+FFFD with `UNMAPPED_CHARACTERS`

## Problem

Some LaTeX papers embed letters such as ℕ, 𝔸 and 𝟙 as small images (Type 3 bitmap fonts). The PDF stores only a number for each, so no text parser can know the letter. PyMuPDF returns the number as a letter code. That is right for this font and wrong for others, so copying it would mean guessing.

## Size

Measured on the 29 arXiv papers, before the dingbat fix added 3 more characters:

| | Characters | Different glyphs |
|---|--:|--:|
| All 14 affected papers, where PDFium reports no mapping | 683 | 53 |
| arXiv 2109.03204 | 473 | 16 |

The validation counts 812 unknown characters. The other 129 are all in arXiv 2211.03535, where the PDF itself maps them to "unknown", so they were not grouped by glyph here.

In 2109.03204, 10 of the 16 glyphs are blackboard letters and digits (N, A, 1, Y, L, S, P, X, B, Z), which make up 355 characters. The other six are pieces of large brackets (118). I checked them on rendered images, where they are sharp and easy to tell apart.

**So the task is small: recognize a glyph once per font, then reuse the answer.** It does not need OCR of whole pages.

## Options

| Option | License | Assessment |
|---|---|---|
| **A. Compare the glyph image with known letter shapes** | Our code. Reference shapes could be rendered from the AMS fonts (SIL Open Font License); the `bbm` fonts are described as free to use, modify and distribute | **Preferred.** Deterministic, offline, no model. Can answer "unknown". Covers only the fonts we have shapes for |
| B. Tesseract | Apache-2.0, also for its models; needs Leptonica (BSD) | Suited to scanned pages. Support for blackboard letters was not confirmed. Not enough alone |
| C. RapidOCR with PaddleOCR models | Apache-2.0, code and models | Same doubt about maths letters; adds ONNX Runtime |
| D. pix2tex and similar formula models | Not confirmed | Reads whole formulas and can invent content. Not suitable for silent use |
| E. Surya | Code license changed over time; model weights have a revenue limit | **Rejected**: restrictive for a commercial product |

Licenses come from web searches of the projects' own pages, not from a full review. Read the license files before adding anything.

## Proposed design

- A separate component behind its own interface, off by default. It is not part of the PDF adapter.
- Input: the glyph image, rendered with PDFium, and its font. Output: a character with a score, or nothing.
- Accept a match only if it is clearly better than the second best. Otherwise keep U+FFFD.
- Record every recovered character as a derived value with its page, method and version. Keep a warning on the page, so that recovered text is never presented as original.
- Cache by font and glyph.

## Done when

1. It has its own tests, including look-alike letters and glyphs that are not letters.
2. **No wrong letter** on the corpus. Leaving a glyph unknown is acceptable.
3. At least 95% of the 355 blackboard characters in 2109.03204 are recovered, checked against its HTML version.
4. It is also measured on at least three papers that were not used to build it.
5. Integrity checks, page references and default output are unchanged when it is off.
6. No copyleft or revenue-limited code, model or font is added.

OCR of scanned pages is separate work with its own quality checks. The two can share the rendering step and the interface.

## Sources

[AMS fonts](https://www.ams.org/tex/type1-fonts.html), [bbm fonts](https://ctan.org/pkg/bbm), [Tesseract](https://github.com/tesseract-ocr/tesseract/blob/main/README.md), [RapidOCR](https://github.com/RapidAI/RapidOCR), [Surya](https://github.com/datalab-to/surya)
