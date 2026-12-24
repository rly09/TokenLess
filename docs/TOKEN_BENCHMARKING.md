# Token Benchmarking and Quality Evaluation

## 1. Purpose

Prove whether TokenLess reduces model input usage and whether the reduced context still supports correct answers.

A smaller Markdown file is not sufficient evidence.

## 2. Benchmark dataset

Build a legally usable, representative corpus:
- Text-heavy research papers.
- Scanned lecture notes.
- Tables and financial reports.
- Technical manuals.
- Documents with equations.
- Multi-column PDFs.
- Image-heavy PDFs.
- Documents with repeated headers/footers.
- Long documents with repeated concepts.

Record source, license/permission, page count, language and document category.

## 3. Baselines

Compare:
1. Provider-native PDF workflow where measurable.
2. Full extracted text.
3. Cleaned extracted text.
4. Structured Markdown.
5. Lossless deduplication.
6. Query-aware retrieval.
7. Combined TokenLess pipeline.

Do not compare incompatible measurement types.

## 4. Token measurements

For each condition, record:
- Model/provider.
- Exact model identifier and date.
- Tokenizer identifier/version.
- Input content sent.
- Document-context token count.
- Full prompt input tokens when available.
- Provider-reported usage where available.
- Whether images/vision were included.
- Cache behavior if known.
- API pricing snapshot if calculating cost.

Use the same tokenizer for comparable text before/after counts.

## 5. Quality evaluation

Create questions with reference answers and source pages.

Measure:
- Answer correctness.
- Completeness.
- Citation/page accuracy.
- Retrieval recall.
- Unsupported-claim rate.
- Preservation of numbers, units, dates, negations and exceptions.
- Table and equation interpretation.

Use human review for a meaningful sample. Automated LLM judges can assist but should not be the only quality measure.

## 6. Metrics

Token reduction:
`(baseline_tokens - optimized_tokens) / baseline_tokens * 100`

Retrieval recall:
`relevant source chunks retrieved / all relevant source chunks`

Quality retention:
Compare answer scores under optimized context against the full-context baseline.

Cost reduction:
Only calculate when actual provider usage and applicable pricing are known. Account for caching, image processing, output tokens and other billing rules.

## 7. Reporting

Publish:
- Dataset composition.
- Exclusions and failures.
- Hardware and software versions.
- Parser/OCR/embedding versions.
- Tokenizer/model identifiers.
- Median, p90 and per-category results.
- Quality metrics and confidence intervals where appropriate.
- Known limitations.

## 8. Release gate

Do not use marketing claims such as “saves 70% of AI tokens” until:
- The test set is documented.
- Baselines are comparable.
- Token counts are reproducible.
- Quality degradation is measured.
- Results include failures and outliers.
- Claims clearly identify the tested platforms and models.

## 9. Proposed quality gate for retrieval (needs approval)

Declare before running Phase 2 experiments:

- Retrieval recall of at least 95% at the default budget on questions with known source pages.
- No drop in answers that depend on numbers, units, negations or exceptions.
- Overall answer score within 2 percentage points of the full-text baseline.
- At least 100 questions across at least 5 document categories.

These numbers are starting proposals, not results. Results against them: `RETRIEVAL_EVALUATION.md`, section 7.

## 10. Provider measurement protocol (not yet run)

Answer quality has its own protocol: `ANSWER_QUALITY_EVALUATION.md`. It is prepared and not yet run. It uses a provisional
margin of 5 points, because 92 questions cannot show the 2 points of section 9.

Requires an API key, a budget and the owner's consent, because documents leave the device. Use only
synthetic or public documents.

1. Send the same question with (a) the PDF, (b) raw extracted text, (c) TokenLess Markdown.
2. Record provider-reported input tokens, model ID, date, cache fields and image settings.
3. Subtract a question-only request to isolate document cost.
4. Repeat (a) and (b) with caching on, over a session of 10 questions.
5. Keep these results in a separate table from local counts.

A token-counting endpoint returns an estimate, so label it separately from billed usage.
