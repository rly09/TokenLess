# Answer Quality Evaluation

**Status on 2026-12-24: prepared and reviewed in part, not run.** No language model has been called. There is no answer quality result yet,
and nothing in this document is evidence that TokenLess keeps answer quality. How the code works:
`LLM_EVALUATION_ARCHITECTURE.md`.

## 1. Question

Does a model answer as correctly and completely from a TokenLess context of 2,000 tokens as from the full text?

| Arm | Context | Runs |
|---|---|---|
| A. `full_text` | All extracted text, with page marks | 2 |
| A2. `full_markdown` | All extracted text as TokenLess Markdown. Separates the effect of the format from the effect of selection | 1 |
| B. `truncation` | The start of the text, up to the budget | 2 |
| C. `bm25` | TokenLess, BM25 | 2 |
| D. `semantic` | TokenLess, bge-small | 2 |
| E. `hybrid` | TokenLess, BM25 and bge-small | 2 |

Question, instructions, model and settings are the same in every arm. The budget covers the complete prompt. The order
of the requests is random with a fixed seed.

## 2. Data

| Split | Documents | Answerable | Unanswerable | Use |
|---|---|---|---|---|
| Development | 9 | 37 | 6 | Pilot: check the pipeline, the judge and the cost |
| Test | 16 | 92 | 8 | The result. Run once, after the review |

The test questions are those of `RETRIEVAL_EVALUATION.md`, unchanged. All documents are public: works of the US
government, public domain, or CC BY 4.0.

**Reference answers** (`research/answers/references.jsonl`) were drafted from the PDFs, not from retrieval output. Each
has the required facts, the conditions and details, the needed numbers, the pages and a short quote. A program found all
143 answers' quotes on their pages with an independent parser (PyMuPDF). That proves that the quote is there, not that
the answer is right.

**One AI model family did too much of this.** Claude wrote the questions, drafted the references, and is the proposed
judge. A person therefore has to review:

1. **Before the test run:** 30 random test questions, with a share for each type, and 21 more that the author flagged
   as ambiguous (`research/answers/review/`). The gate refuses the test run until the freeze names a reviewer.
   **Done on 2026-12-24**, see below.
2. **After the test run:** about 60 answers, graded without knowing the arm or the judge's verdict.

**Result of the review** (`research/answers/review/review_report.md`):

| References | Number | Test questions |
|---|---|---|
| Reviewed by a person | 51 | 45 |
| **Not reviewed by a person** | **92** | **55** |

- Of the 30 random ones, 28 were approved and 2 corrected. So up to 22.1 % of all drafts could need a correction (95 %
  interval). Both corrections changed the description, not the main number.
- Of the 21 flagged ones, 16 were approved and 5 corrected. None of the 51 was rejected.
- Version 2 changes 12 references. Version 1 is kept in `research/answers/versions/`, with every change, its reason and
  who decided it. Two of the 12 were changed for consistency and still count as not reviewed.
- The questions and all 858 prompts are byte-identical to those before the review.

## 3. Measures

| Measure | How | Model needed |
|---|---|---|
| Correct | Every required fact is stated, nothing is contradicted | Judge |
| Completeness | Share of required facts, conditions and details that are stated | Judge |
| Conditions and details | The same for exceptions, conditions and details alone | Judge |
| Needed numbers present | Compares quantities, with units such as "million" | No |
| Contradicts the reference | At least one fact is contradicted | Judge |
| Unsupported claim (hallucination) | A claim that neither the shown reference pages, the cited pages nor the reference support | Judge |
| Declines | The answer says that the document does not contain it. Right only for the unanswerable questions | Judge |
| Cites a reference page; cites only pages it was shown | Page numbers | No |
| Input and output tokens, cost, latency | Usage reported by the provider; time of the request | No |

- The judge does not see the arm, and never sees the retrieval result as evidence. The retrieval engine judges nothing.
- An answer that the provider refuses counts as wrong, because a user would get no answer. A technical error counts as
  **unmeasured**, never as zero.
- If the judge accepts an answer that lacks a needed number, the report lists it for a person.

## 4. Statistics and the five-point margin

Reported for each arm against the full text: the paired difference, a 95 % bootstrap interval over documents, a cautious
lower limit, wins and losses, every document, every question type, and every failure. Two runs of a question are averaged
first, so they do not count as two questions.

**The margin of 5 points is a provisional threshold for this experiment, not proof of equal quality.** An observed
difference inside it is not a success. The report says "a loss larger than the margin is unlikely" only if the lower
limit of the interval *and* the cautious exact limit are above -5 points. Otherwise it says "inconclusive".

**The sample is probably too small for that.** With 92 questions the exact limit alone is 3.9 points even if no answer
gets worse. With two losses and no win it is 7.6 points: inconclusive. Sixteen documents are also few for an interval over
documents. The test can show a large loss, and can estimate the size of a small one. A claim within 2 points, as
the proposed quality gate asks, needs about 800 questions.

## 5. What is not measured

- Answers, costs and latency: everything that needs a model. The tables say "unmeasured".
- Provider savings. Token counts are local (`o200k_base`). A bill also depends on caching, and the evaluation turns
  caching off. With caching, a repeated full document is much cheaper than here.
- PDFs as a platform would read them. The baseline is our extraction, so its errors affect every arm: page 45 of `nbs-sp330`
  prints 10⁶ and all arms see "106".
- Other models, languages, budgets, and questions about a whole document.

## 6. Rehearsal

`python -m answers rehearse` runs all 1,573 requests through local functions in place of the models. It tests the pipeline
from prompt to report. Its output is marked SIMULATED and never leaves `.cache/`. It is not a result.

## 7. Repeat

```bash
cd research
../.venv/bin/python -m answers prepare      # build all prompts locally
../.venv/bin/python -m answers review       # sheets for the human review; refuses if the sheet has decisions
../.venv/bin/python -m answers freeze       # with --reviewed-by "<name>" after the review
../.venv/bin/python -m answers verify       # nothing changed since the freeze
../.venv/bin/python -m answers estimate     # what would be sent, and the cost
../.venv/bin/python -m answers rehearse --split test
```

It needs the corpus, the bge-small model and the tokenizer. The steps that call a model are in
`LLM_EVALUATION_ARCHITECTURE.md`, section 4.
