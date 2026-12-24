# MCP Server: Test with a Real Model

2026-12-24. Question: does the server work with an actual AI model, not only with a simulated client? **Yes, in Codex with one model and
one paper.** Seven of eight answers were complete and correct. One was incomplete, for a reason that lay partly in TokenLess.
That is fixed, and the question was answered completely in three of three new runs.

This is a functional test, not a measurement of answer quality: one paper, one run for each question, no comparison with the whole PDF.

## Setup

| | |
|---|---|
| Client | Codex CLI 0.179.0-alpha.5.1 (in ChatGPT 26.1215), macOS arm64, signed in with a ChatGPT plan. No API key |
| Model | `gpt-6-luna`, reasoning effort high |
| Paper | *3D molecule generation by denoising voxel grids*, arXiv 2306.07473v2, 21 pages, 23,356 tokens of text (estimate) |
| Server | TokenLess at `591e2cb` for the first runs, then with the fix below; `bge-small-en-v1.5` installed, default settings, one allowed folder |
| Isolation | A new session for each question. Shell, web, browser and apps were off, so the PDF was reachable only through TokenLess |
| References | Written from the PDF before any answer was seen; two of the table pages were also checked as images |

The skill was not installed. The model had only the instructions of the server. Claude Code was not tested with a model: its command line
was not signed in.

## Answers compared with the PDF

| Question | Search | Facts found | Pages cited | Result |
|---|---|---|---|---|
| Stability and strain energy, two models | hybrid | 4 of 4 | 8, 9 | Correct |
| Values from a results table | auto (hybrid) | 3 of 3 | 10, 18 | Correct |
| Learning rate, which the paper gives twice, differently | auto | 3 of 3 | 7, 17 | Correct; it reported the contradiction |
| Why the rotation-equivariant variant did worse, asked in other words | semantic | 4 of 4 | 16, 17 | Correct |
| Training time in hours, which the paper does not state | auto | 2 of 2 | 17 | Correct; it said so and invented nothing |
| Van der Waals radii | bm25 | 2 of 2 | 10 | Correct |
| Elements used and ignored, with a budget of 500 | auto | **1 of 3** | 16 | **Incomplete** |
| Does the method win on the small dataset? | auto | 2 of 2 | 8 | Correct; it did not transfer the result of the large dataset |

- 21 of 23 expected facts were found. No number was wrong, and every cited page contains the fact it was cited for.
- One loose statement: the last answer says that the paper calls lower strain energy better. The paper only says that values close to those of the
  real data are lower.

## The incomplete answer

The paper says on page 7 that P, I and B were ignored because they are rare. The model answered that it could not establish this.

1. The best passage needs about 920 tokens, so all three calls with 500 returned `budget_insufficient`. The reply named the budget that would be enough,
   but the question had fixed it at 500.
2. The model turned to `search_document`. Its extract of the right passage was cut shortly before the sentence, three times. The extract starts at the
   sentence that shares most words with the query, and all words count the same.

The same question without the fixed budget was answered completely, with the correct page.

### Fixed

- If the best passage does not fit, `retrieve_context` returns its consecutive, complete sentences that match the question best. Cuts are marked. Tables, lists
  and code are never cut, and footnotes stay. The status is `budget_insufficient`, with a budget that is enough for the whole passage. This was checked on
  the paper with keyword search: nine questions, each with 28 budgets from 300 to 1,650.
- Before, a shorter and less relevant passage could take the place of the best one. Now part of the best one is returned.
- An extract of `search_document` is chosen by its complete sentences, and rare words of the query count more.

The core is unchanged: the `tokenless` command still never cuts a passage.

The same question with the same budget of 500, three new runs with the final code: all three facts each time, page 7 cited correctly, 12 to 23 s. Only this question was
repeated, so the other seven answers are from before the change. The fix was made for this case; on other documents its effect is not measured.
A part can still miss the answer: with 500 tokens, one of three earlier wordings of the question gets another part of the passage, and up to
400 there is often no room for any text.

## Speed

| Step | Time |
|---|---|
| First ingest, with vectors | 16.9 s |
| Ingest again in a new session | 0.13 to 0.17 s |
| Search or retrieval | 0.01 to 0.45 s |
| Complete answer | 13 to 26 s; 28 s with the first ingest |

At most three sessions ran at once, and they shared one data folder without errors.

## Tokens

The model often asked for more than the default of 2,000: 1,500 to 8,214. The replies stayed within the budgets by the server's own estimate. Codex reported 42,000 to
102,000 input tokens for each question, 75 to 93 % of them cached. Most of that is Codex itself, counted again in every step. **This test shows no
saving**, because the same questions were not asked with the whole PDF.

## Compatibility notes

- `gpt-6-luna` calls MCP tools through the "code mode" of Codex. With `code_mode_host` disabled, it cannot call them. The model then said that it could not read the PDF.
- Without a person to approve calls (`codex exec`), the server needs `default_tools_approval_mode = "approve"`, best together with
  `enabled_tools` without `delete_document`.

## Automated tests of the final code

Commit `bcb5f93`, CI run 51551028074 on 2026-12-24: all 11 jobs passed. They use no AI model.

| Platform | Python 3.11 | Python 3.15 |
|---|---|---|
| Linux x64 | 532 passed, 25 skipped | 532 passed, 25 skipped |
| Linux arm64 | 532 passed, 25 skipped | 532 passed, 25 skipped |
| macOS | 532 passed, 25 skipped | 532 passed, 25 skipped |
| Windows x64 | 525 passed, 32 skipped | 525 passed, 32 skipped |

The other three jobs are lint, format and types, and the wheel on Linux and Windows. On a Mac with the downloaded models, tokenizers and test documents and the PyMuPDF comparison package, all 557
tests passed. In CI the tests that need those are skipped, among them semantic search with the real model. Windows also skips the tests for links
and Ctrl+C.

## Not tested

Claude models, the ChatGPT chat window, other clients, the skill, scanned or very long PDFs with a model, repeated runs of the other questions.
