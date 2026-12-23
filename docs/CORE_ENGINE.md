# Core Engine Specification

## 1. Responsibility

The core engine ingests documents, extracts structured content, performs conservative optimization, indexes content and returns query-relevant context with provenance.

It does not control browser UI, interact with provider websites, or make claims about provider billing.

## 2. Canonical pipeline

```text
DocumentInput
  -> Validation
  -> PageDetection
  -> Extraction
  -> CanonicalBlocks
  -> Normalization
  -> SafeOptimization
  -> Chunking
  -> Indexing
  -> QueryRetrieval
  -> ContextAssembly
  -> TokenReport
```

## 3. Canonical block fields

Every extracted block should support:
- Stable block ID.
- Document ID.
- Page number (1-indexed).
- Block type: heading, paragraph, list, table, equation, caption, footnote, image reference, unknown.
- Text or structured payload.
- Bounding box when available.
- Reading order.
- Source offsets when available.
- Extraction confidence.
- Transformation history.
- Provenance links to original blocks.

## 4. Public core operations

Proposed language-level interface:

```python
document = optimizer.ingest(path, options=IngestOptions())
report = optimizer.optimize(document, profile="safe")
result = optimizer.retrieve(
    document_id=document.id,
    query="Explain the main method",
    token_budget=2500,
    tokenizer="target-model-tokenizer",
)
```

These are conceptual interfaces. Final names and types must be agreed in code before integration.

Implemented (`tokenless_core`):

```python
document = ingest(path, limits=Limits())  # raises TokenlessError
result = optimize(document, EngineConfig())  # OptimizedDocument with audit trail
markdown = to_markdown(result)
report = build_token_report(result, counter)  # counter: TokenCounter
```

Each page of the result has `footnotes` and `captions`, which link blocks (`DATA_MODELS.md`, section 3).

For a question about a document, `ContextEngine` indexes the PDF once and selects passages within a token budget:

```python
engine = ContextEngine(IndexStore(folder / "index.sqlite3"))
index = engine.index(path)  # parses only if there is no current index
result = engine.build_context(index, question, counter, TokenBudget(2000))  # ContextResult
```

See `CONTEXT_ENGINE.md`. Profiles are not implemented. `optimize` behaves as the `safe` profile.

## 5. Core modules

### intake
- File validation.
- Hashing.
- Page count and encryption checks.
- Resource limits.

### parsers
- PDF text extraction.
- Layout extraction.
- OCR adapter.
- Table extraction.
- Parser capability reporting.
- `IsolatedParser` (default): runs any `Parser` in a worker process with enforced limits. See `ARCHITECTURE.md`, section 4.

### normalization
- Whitespace normalization.
- Line-wrap repair.
- Header/footer candidate detection.
- Reading-order reconstruction, also for pages whose columns change.
- Footnotes and their references; captions and their figures or tables.
- Paragraphs interrupted by a column break, float or note.
- Table/list/heading normalization.

### optimizer
- Exact duplicate detection.
- Safe boilerplate removal.
- Compact serialization.
- Transformation audit trail.
- Reversibility metadata.

### retrieval
- Chunking.
- Lexical search.
- Optional embedding search.
- Reranking.
- Neighbor expansion.
- Token-budget assembly.

### tokenizers
- Tokenizer interface.
- Provider/model adapters.
- Fallback estimator with explicit approximate label.

### reporting
- Counts.
- Warnings.
- Savings calculation.
- Provenance and transformation report.

## 6. Optimization profiles

- `safe`: lossless/conservative cleanup only.
- `balanced`: safe cleanup plus query-aware retrieval and optional near-duplicate selection.
- `compact`: more aggressive context selection; must label omitted content and preserve original source.
- `custom`: explicit user-defined token budget and feature toggles.

Never silently summarize or discard source content during ingestion.

## 7. Error model

Errors should have stable codes, a human-readable message, stage, retryability and optional page reference.

Implemented: `FILE_NOT_FOUND`, `UNSUPPORTED_FILE_TYPE`, `PDF_ENCRYPTED`, `PDF_CORRUPT`,
`FILE_TOO_LARGE`, `PAGE_LIMIT_EXCEEDED`, `TIME_LIMIT_EXCEEDED`, `MEMORY_LIMIT_EXCEEDED`,
`TEXT_LIMIT_EXCEEDED`, `WORKER_START_FAILED`, `WORKER_CRASHED`, `WORKER_INVALID_RESPONSE`,
`TOKENIZER_UNAVAILABLE`, `INVALID_CONFIG`. Page conditions such as `OCR_REQUIRED` are warnings, not errors.

`WORKER_CRASHED` can also mean that memory ran out: PDFium ends its process when it gets none, and the
reason is then unknown. Only `WORKER_START_FAILED` is marked retryable.

Limits, set in `Limits` or in the `[limits]` section of the configuration file:

| Setting | Default | Enforced by |
|---|--:|---|
| `max_file_bytes` | 100 MiB | Application, before the worker starts |
| `max_pages` | 2,000 | Worker; checked again by the application |
| `max_text_chars` | 10,000,000 | Worker, after each page; checked again by the application |
| `max_seconds` | 300 | Application kills the worker. Wall-clock time, including its start |
| `max_memory_bytes` | 1 GiB (at least 128 MiB) | Operating system |

These limits hold for one document. The number of documents parsed at once is not limited
(`issues/0002-concurrency-and-memory-budget.md`).

The 54 real documents needed at most 293 MiB, 881,000 characters and 12 seconds.

Full planned set:
- `UNSUPPORTED_FILE_TYPE`
- `PDF_ENCRYPTED`
- `PDF_CORRUPT`
- `FILE_TOO_LARGE`
- `PAGE_LIMIT_EXCEEDED`
- `OCR_REQUIRED`: the page is an image without text
- `OCR_RECOMMENDED`: mostly graphics; text inside them was not read
- `UNMAPPED_CHARACTERS`: some characters are unknown and written as U+FFFD
- `FORM_FIELDS_NOT_EXTRACTED`: a filled form field, or a ticked box, is missing from the text
- `PARSER_PARTIAL_RESULT`
- `TOKENIZER_UNAVAILABLE`
- `LOW_RETRIEVAL_CONFIDENCE`
- `LOCAL_SERVICE_UNAVAILABLE`

## 8. Performance targets

Set initial targets only after measuring on a defined development machine and fixture set. Record:
- File size.
- Page count.
- Text/image page ratio.
- Processing time.
- Peak memory.
- Token counts.
- Parser and model versions.

Do not set arbitrary universal speed claims.
