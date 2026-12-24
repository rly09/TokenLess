# Report of the reference review

Reviewer: Roshan Lal Yogi. Decisions, edits and freeze: 2026-12-24. Claude drafted the answers, recorded the decisions and made the edits. No language model was called for an evaluation.

## 1. Result

| Group | Reviewed | Approved | Corrected | Rejected |
|---|---|---|---|---|
| Random sample of the test questions | 30 | 28 | 2 | 0 |
| Flagged by the author | 21 | 16 | 5 | 0 |
| **Total** | **51** | **44** | **7** | **0** |

**92 of the 143 references have not been reviewed by a person:** 55 test and 37 development questions. The name in the freeze covers the 51 only. With 2 corrections in 30, up to 22.1 % of all drafts could need one (95 % interval). The status of each reference is in [review_status.json](review_status.json).

## 2. All 51 decisions

The sheet is [reference_review.csv](reference_review.csv). It shows version 1 of the answers.

| # | Question | Group | Decision | Comment |
|---|---|---|---|---|
| 1 | `PMC1314914-02` | sample | accept | Keep the answer scoped to the paper's own study. |
| 2 | `PMC1314914-03` | sample | accept |  |
| 3 | `PMC1314914-04` | sample | correct | Replace the answer with "52.1 µg/L, the arithmetic mean urinary arsenic concentration reported for 118 children living less than 0.5 miles from the Ruston/North Tacoma smelter." Remove the unsupported standard deviation claim for 42.5. |
| 4 | `PMC13553206-01` | sample | accept |  |
| 5 | `PMC13553206-02` | sample | accept |  |
| 6 | `PMC13553206-04` | sample | accept |  |
| 7 | `PMC13553206-05` | sample | accept |  |
| 8 | `PMC13553206-06` | sample | accept | Accountability of decision-makers is useful explanatory context, not a mandatory answer component. |
| 9 | `PMC6945217-03` | sample | accept |  |
| 10 | `PMC6945217-05` | sample | accept | Require selective ring vaccination of contacts; "ring vaccination" alone is insufficient for a fully correct answer. |
| 11 | `arxiv-2306.07473v2-04` | sample | accept | Keep 75.0% for the main VoxMol configuration and 40.3% for EDM. Do not mix alternative configurations. |
| 12 | `arxiv-2306.07473v2-06` | sample | accept | Random rotation and random translation are required. Numerical parameters are optional details. |
| 13 | `arxiv-2405.07071v1-03` | sample | accept | Both the stronger labor-pooling effect and the exception involving micro-level transaction data are required. |
| 14 | `arxiv-2405.07071v1-05` | sample | accept | 0.319 is mandatory. Standard error and significance level are supporting details. |
| 15 | `arxiv-2409.04538v1-05` | sample | accept | All three sample counts (500, 151, 31) are mandatory. |
| 16 | `fed-financial-statements-2023-01` | sample | accept | Individual purchases and sales are mandatory. Settlement-date basis and non-financing treatment are explanatory details. |
| 17 | `fed-financial-statements-2023-07` | sample | accept | Accept the document-does-not-contain-the-answer response. |
| 18 | `irs-p527-02` | sample | accept | Accept 70 cents per mile. Rental-activity vehicle context is optional. |
| 19 | `irs-p527-04` | sample | accept | Accept July, with ready-and-available-for-rent as the explanation. |
| 20 | `irs-p527-05` | sample | accept | Accept 9 years under ADS. |
| 21 | `irs-p527-06` | sample | accept | The four listed depreciation requirements are sufficient. Exclusions are separate limitations and need not be mandatory answer components. |
| 22 | `irs-p550-03` | sample | accept | A bare "No" is sufficient; the US versus foreign property explanation is optional. |
| 23 | `irs-p946-03` | sample | accept |  |
| 24 | `nbs-jres-45-255-1950-02` | sample | accept |  |
| 25 | `statutes-61-495-1947-02` | sample | accept | The correct salary is $14,000 per year. Preserve the correct source-page association. |
| 26 | `statutes-61-495-1947-04` | sample | accept |  |
| 27 | `statutes-61-495-1947-06` | sample | accept | Marine Corps is required; Navy alone is insufficient. |
| 28 | `statutes-61-495-1947-07` | sample | accept |  |
| 29 | `tseg-1081-03` | sample | correct | Replace the answer with: "124 cisterns, with a combined capacity of 27,101 historical water tons, equivalent to approximately 2,710,100 litres." |
| 30 | `tseg-1081-06` | sample | accept | Accept both "one gulden" and "twenty stuivers" as equivalent answers. |
| 31 | `fed-h41-2024-03-14-01` | flagged | accept | Require the weekly average, not the Wednesday level. |
| 32 | `fed-h41-2024-03-14-02` | flagged | correct | Accept either $167,619 million (weekly average) or $167,463 million (Wednesday, March 13 level), but require the answer to identify which measurement it provides. |
| 33 | `journal.pmed.0020124-02` | flagged | accept | Both rapid alternation and opposite refutations are required. |
| 34 | `nbs-sp330-04` | flagged | accept | Preserve the exponent in 1 × 10^-6. The extracted text loses this exponent, so do not treat the extraction artifact as the correct answer. |
| 35 | `occ-annual-report-2022-05` | flagged | accept | The document-does-not-contain-the-answer response is the correct reference. Preserve the unanswerable classification. |
| 36 | `nbs-sp330-05` | flagged | accept | The document-does-not-contain-the-answer response is the correct reference. Preserve the unanswerable classification. |
| 37 | `irs-p946-02` | flagged | accept | Require both the amended-return procedure and the six-month deadline excluding extensions. The original return must have been filed on time. The exact statement wording is optional supporting detail. |
| 38 | `irs-p946-04` | flagged | accept |  |
| 39 | `irs-p550-01` | flagged | correct | Keep the 2025 and previous-year limits mandatory, including married-filing-separately limits. Make the high-income reduction optional context. If mentioned, include the $500,000 MAGI threshold ($250,000 for married filing separately) and the stated minimum limit. |
| 40 | `fed-financial-statements-2023-04` | flagged | accept |  |
| 41 | `bea-gdp-2024q1-04` | flagged | correct | Require "$20,695.2 billion at a seasonally adjusted annual rate (SAAR)." The annual-rate qualification is mandatory. |
| 42 | `budget-fy2025-05` | flagged | accept | Keep eligibility as contextual qualification. |
| 43 | `budget-fy2025-07` | flagged | correct | Make the 10-year total ($5,000 million) and five-year total ($3,125 million) optional. Require the 2025 amount ($1,625 million) and the annual amount ($375 million from 2026–2034). |
| 44 | `nbs-jres-45-255-1950-05` | flagged | accept | Require both the projection of a higher-dimensional eigenvalue manifold onto a one-dimensional manifold and the resulting overlap of different vibrational modes. The rectangular membrane example is optional. |
| 45 | `arxiv-2306.07473v2-02` | flagged | accept |  |
| 46 | `arxiv-2409.05238v1-03` | flagged | accept | Millimeter-wave frequency is important context. |
| 47 | `arxiv-2409.05238v1-05` | flagged | correct | Accept "DS SIMULIA" and "Dassault Systèmes SIMULIA". Do not accept "Dassault Systèmes" alone because it does not identify the specific provider. |
| 48 | `PMC13553206-03` | flagged | accept |  |
| 49 | `bea-gdp-2024q1-06` | flagged | accept | The document-does-not-contain-the-answer response is the correct reference. Preserve the unanswerable classification. |
| 50 | `PMC1314914-07` | flagged | accept | The document-does-not-contain-the-answer response is the correct reference. Preserve the unanswerable classification. |
| 51 | `tseg-1081-07` | flagged | accept | The document-does-not-contain-the-answer response is the correct reference. Preserve the unanswerable classification. |

## 3. Every change

12 references, 33 fields. The machine-readable list is [changes-v2.json](../versions/changes-v2.json). A test rebuilds the current file from version 1 and this list, so an unrecorded change is found.

### PMC1314914-04

Wording given by the reviewer. The document does not call 42.5 a standard deviation. Decided in: review sheet, decision and comment. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| answer | 52.1 µg/L on average (standard deviation 42.5), an arithmetic average of 118 children. | 52.1 µg/L, the arithmetic mean urinary arsenic concentration reported for 118 children living less than 0.5 miles from the Ruston/North Tacoma smelter. |

### tseg-1081-03

Wording given by the reviewer. The litres are an estimate in the source, not an exact equivalence. Decided in: review sheet, decision and comment; approval of 2026-12-24, item 5. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| answer | 124 cisterns, with a total capacity of 27,101 tons (an estimated 2,710,100 litres). | 124 cisterns, with a combined capacity of 27,101 historical water tons, an estimated 2,710,100 litres. |

### budget-fy2025-07

Both totals become optional. Decided in: review sheet, decision and comment. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| required | $1,625 million in 2025; $375 million in each year from 2026 to 2034; $5,000 million in total for 2025-2034 | $1,625 million in 2025; $375 million in each year from 2026 to 2034 |
| qualifiers | $3,125 million in total for 2025-2029; The unit is millions of dollars | $3,125 million in total for 2025-2029; $5,000 million in total for 2025-2034; The unit is millions of dollars |
| numbers | 1625, 1.625 billion, 1625 million; 375, 375 million; 5000, 5 billion, 5000 million | 1625, 1.625 billion, 1625 million; 375, 375 million |
| review_note | Checked on the page image. Decide whether the 10-year total must be required. | Checked on the page image. Human review: both totals are optional. |

### fed-h41-2024-03-14-02

Either value is accepted, but the answer must say which measurement it is. Decided in: review sheet, decision and comment. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| required | $167,619 million (weekly average) or $167,463 million (Wednesday) | $167,619 million (weekly average) or $167,463 million (Wednesday, March 13); The answer says whether its value is the weekly average or the Wednesday level |
| qualifiers | The answer says which of the two it is | (none) |
| review_note | The question does not say which column. Either value is accepted. | The question does not say which column. Human review: either value is accepted if the answer says which one it is. |

### irs-p550-01

The limits for married filing separately become mandatory. The reduction for high incomes stays optional and gets its complete thresholds. Decided in: review sheet, decision and comment. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| required | The 2025 limit is $40,000; The limit of the year before was $10,000 | The 2025 limit is $40,000; The 2025 limit is $20,000 if married filing separately; The limit of the year before was $10,000; The limit of the year before was $5,000 if married filing separately |
| qualifiers | $20,000 and $5,000 if married filing separately; The limit is reduced for modified adjusted gross income over $500,000, not below $10,000 | The 2025 limit is reduced for modified adjusted gross income over $500,000 ($250,000 if married filing separately), but not below $10,000 |
| numbers | 40000; 10000 | 40000; 20000; 10000; 5000 |
| evidence | p. 2: "has been increased to $40,000"; p. 2: "limit on the deduction was $10,000"; p. 51: "overall limit of $40,000" | p. 2: "has been increased to $40,000"; p. 2: "limit on the deduction was $10,000"; p. 51: "overall limit of $40,000"; p. 51: "over $500,000 ($250,000 if" |

### bea-gdp-2024q1-04

The annual rate becomes mandatory. Decided in: review sheet, decision and comment. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| answer | $20,695.2 billion, at a seasonally adjusted annual rate. | $20,695.2 billion at a seasonally adjusted annual rate (SAAR). |
| required | It was $20,695.2 billion | It was $20,695.2 billion; It is a seasonally adjusted annual rate |
| qualifiers | It is a seasonally adjusted annual rate | (none) |
| evidence | p. 17: "20,455.0 20,695.2" | p. 17: "20,455.0 20,695.2"; p. 17: "Seasonally adjusted at annual rates" |

### arxiv-2409.05238v1-05

The judge does not see the review note, so the accepted names move into the required fact. Decided in: review sheet, decision and comment. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| required | DS SIMULIA | DS SIMULIA. "Dassault Systèmes SIMULIA" is also accepted; "Dassault Systèmes" alone is not |
| review_note | Accept "Dassault Systèmes SIMULIA". | Human review: "Dassault Systèmes" alone does not identify the provider. |

### irs-p946-02

"Excluding extensions" becomes mandatory. Decided in: review sheet, decision and comment; approval of 2026-12-24, item 2. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| required | Within 6 months of the due date of the return; By filing an amended return | Within 6 months of the due date of the return; The due date excludes extensions; By filing an amended return |
| qualifiers | The due date excludes extensions; The return was filed on time; Write "Filed pursuant to section 301.9100-2" on the election statement | The return was filed on time; Write "Filed pursuant to section 301.9100-2" on the election statement |
| review_note | The question says only "how long"; the amended return is counted as required. | Human review: the amended return and the due date without extensions are both required. |

### tseg-1081-06

Twenty stuivers is accepted as the same amount. Decided in: review sheet, decision and comment; approval of 2026-12-24, item 2. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| required | One gulden per boat | One gulden per boat, or the equal amount of twenty stuivers |

### nbs-sp330-04

The same accuracy written as 1 × 10⁻⁶ is accepted, also by the number check. Decided in: review sheet, decision and comment; approval of 2026-12-24, item 2. Reviewed as a whole: yes.

| Field | Before | After |
|---|---|---|
| required | About 1 in 10⁶ | About 1 in 10⁶, which can also be written as 1 × 10⁻⁶ |
| numbers | 1000000, 1 in 10^6, 10⁶, 10^6, 1 million | 1000000, 1 in 10^6, 10⁶, 10^6, 1 million, 10^-6 |

### bea-gdp-2024q1-01

Consistent with bea-gdp-2024q1-04. Not a full review of this reference. Decided in: approval of 2026-12-24, item 3. Reviewed as a whole: **no**.

| Field | Before | After |
|---|---|---|
| answer | Real GDP increased at an annual rate of 1.4 percent in the first quarter of 2024 (third estimate). | Real GDP increased at a seasonally adjusted annual rate of 1.4 percent in the first quarter of 2024 (third estimate). |
| required | Real GDP increased 1.4 percent | Real GDP increased 1.4 percent; It is a seasonally adjusted annual rate |
| qualifiers | It is an annual rate; It is the third estimate | It is the third estimate |
| evidence | p. 1: "annual rate of 1.4 percent in the first quarter" | p. 1: "annual rate of 1.4 percent in the first quarter"; p. 1: "Seasonally adjusted annual rates" |

### bea-gdp-2024q1-03

Consistent with bea-gdp-2024q1-04. Not a full review of this reference. Decided in: approval of 2026-12-24, item 3. Reviewed as a whole: **no**.

| Field | Before | After |
|---|---|---|
| answer | 1.3 percent. | 1.3 percent, at a seasonally adjusted annual rate. |
| required | The increase was 1.3 percent | The increase was 1.3 percent; It is a seasonally adjusted annual rate |
| qualifiers | It is an annual rate | (none) |
| evidence | p. 1: "increase in real GDP was 1.3 percent" | p. 1: "increase in real GDP was 1.3 percent"; p. 1: "Seasonally adjusted annual rates" |

## 4. Not changed: irs-p550-02

The reviewer asked for a check of whether its extension rule is the same as in `irs-p946-02`. **It is not.**

| | Publication 550, page 70 | Publication 946, page 35 |
|---|---|---|
| Rule | Like-kind exchange: receive the property by the earlier of the 180th day after the transfer or "the due date, including extensions, for your tax return" | Late election: amended return "within 6 months of the due date of the return (excluding extensions)" |
| Effect of an extension | Can move the deadline later, up to the 180th day | Does not move the deadline |
| Without the phrase | A reader with an extension may think that the time ends too early | A reader with an extension may think that there is more time than there is |

The rules point in opposite directions, so "consistent with Publication 946" is no reason for a change. But the phrase does decide the deadline in both. The draft states it in the answer and lists it as optional. Open for the reviewer: make "the due date includes extensions" required.

## 5. Freeze

| Input | Version 1 | Now |
|---|---|---|
| questions | `f75a15c4c767…` | unchanged |
| references | `2041749a0446…` | `d90d601b7cd4…` |
| experiment | `4e0468d57a8b…` | unchanged |
| instructions | `60345ad8a456…` | unchanged |
| references-original | not in the freeze | `2041749a0446…` |
| reference-changes | not in the freeze | `f750cf9f0013…` |
| review-sheet | not in the freeze | `e14ee2657675…` |
| review-status | not in the freeze | `96a05e437b08…` |
| prompts-development | `e695392a5683…` | unchanged |
| judge-pages-development | `fe8365342f5f…` | unchanged |
| prompts-test | `f049889d635a…` | unchanged |
| judge-pages-test | `284a8022b526…` | unchanged |

Only the references changed. The questions, instructions, settings, prompts and pages for the judge are the same bytes as before.

## 6. Limits that remain

- **The required "seasonally adjusted" is strict.** For `bea-gdp-2024q1-01` and `-03` the sentence in the document says only "annual rate" or gives no rate at all. "Seasonally adjusted" is in a chart label on the same page. An answer that repeats the sentence exactly now counts as incorrect if the judge applies the fact literally.
- `nbs-sp330-04`: the extracted text loses the exponent for every method, so a model has to infer it.
- The judge does not see review notes. Everything that it must know is in the required facts and details.
