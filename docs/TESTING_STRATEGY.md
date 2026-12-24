# Testing Strategy

## 1. Testing goals

Verify extraction fidelity, safe optimization, retrieval quality, token measurement, privacy, integration behavior and fallback reliability.

## 2. Test layers

### Unit tests
- File validation.
- Text normalization.
- Header/footer detection.
- Hash-based deduplication.
- Chunk boundaries.
- Tokenizer adapter.
- Token budget enforcement.
- Provenance mapping.

### Golden document tests
Maintain fixtures with expected extracted blocks and page references:
- Simple text PDF.
- Multi-column paper.
- Tables.
- Equations.
- Footnotes.
- Repeated headers/footers.
- Scanned pages.
- Mixed text/image pages.
- Rotated pages.
- Non-English content.

### Property tests
- Original source is never mutated.
- Every output block has valid provenance or is explicitly marked generated.
- Lossless transformations preserve normalized semantic content.
- Token counts are non-negative and use declared tokenizer.
- Deletion removes managed data only.

### Integration tests
- Parser to optimizer.
- Optimizer to retrieval.
- Local API to core.
- MCP tools to core.
- Browser bridge authentication.
- Host adapter fallback behavior.

### Security tests
- Malformed PDFs.
- Oversized files.
- Path traversal.
- Unauthorized local API access.
- Invalid origin.
- Prompt injection in document.
- Network calls in offline mode.
- No document-content logging.

### Retrieval benchmark
Not a test that passes or fails. It runs by hand on real documents: `RETRIEVAL_EVALUATION.md`. Its scoring and the
rules for its questions have unit tests.

### Answer quality evaluation
Also run by hand (`ANSWER_QUALITY_EVALUATION.md`). Unit tests cover the grading, the statistics, the approval gate, the spending
limit and the translation for each provider, without a network. `answers.loopback_check` tests the real SDKs against a
local stub. `EMBEDDING_VALIDATION.md` compares the encoder with PyTorch.

## 3. Regression policy

Every discovered extraction or optimization bug should become a fixture or regression test when legally possible.

### What runs in CI

| Event | Tests | Clean installation |
|---|---|---|
| Pull request, manual run `quick` | Linux x64 3.11, Linux arm64 3.15, Windows 3.15, macOS 3.11 | Linux 3.15, Windows 3.11 |
| Push to `main`, manual run `full` | Those four systems, each with 3.11 and 3.15 | Linux, Windows and macOS, each with 3.11 and 3.15 |

Lint and types run first, always. The rest is skipped if the same files, apart from text that no test reads, have already passed
(ADR-029, `scripts/ci_plan.py`). Before merging a change to process isolation, file handling or packaging, start a full run:

```bash
gh workflow run ci.yml --ref YOUR_BRANCH -f scope=full
```

If one job fails for a reason outside the code, repeat only that job with `gh run rerun RUN_ID --failed`.

## 4. Browser tests

Test:
- File picker.
- Drag and drop.
- Multiple uploads.
- Cancellation.
- Upload race.
- Host DOM changes.
- Service offline.
- Permission denied.
- Original upload fallback.
- No accidental duplicate attachment.

## 5. Release gates

No release if:
- Source page mapping is broken.
- A lossless operation silently loses content.
- Original PDF is modified.
- Local-only mode sends content remotely.
- Browser adapter claims success when host replacement did not occur.
- Token report conflates estimates with provider-reported usage.

## 6. Current suite

Commands are in the root `README.md`.

- `tests/unit`: configuration, intake, limits, logging, tokenizer, normalization, furniture, Markdown and module boundaries. Includes Hypothesis property tests for text preservation.
- `tests/integration`: eight fixtures checked against golden Markdown, ground truth, provenance, determinism and unchanged originals.
- Fixture fidelity, provenance and error tests also run against PyMuPDF where `requirements-comparison.lock` is installed, and are skipped otherwise. Golden files cover the default parser only.
- `tests/unit/test_accepted_exceptions.py` and `tests/corpus`: the four exceptions of ADR-008, on generated and on real documents.
- `tests/unit/test_forms.py`: filled forms. A stored value is extracted or reported.
- `tests/integration/test_layout_fixtures.py`: eight generated documents with columns, columns beside figures, small indents, notes, captions and rotation, against known truth and goldens. Create them with `python -m layout.fixtures` from `research/`.
- `tests/unit/test_layout.py` and `test_drawings.py`: layout rules, counterexamples, hostile input.
- `tests/unit/test_isolation.py`: worker limits, crashes, forged answers, clean-up, simultaneous jobs and hostile PDFs. The misbehaving parsers are in `tests/worker_fakes.py`. Jobs meet at a barrier instead of sleeping. Only the test that kills an application polls, because its worker is not a child of the test.
- `tests/unit/test_mcp_parts.py`: allowed folders, background jobs, reply texts and settings of the MCP server.
- `tests/integration/test_mcp_server.py`: the tools as a client sees them, in memory and as a process on stdio. Budgets, errors, many calls at once, clients that give up, network and logs.
- `research/isolation/run_benchmark.py`: cost of isolation, about 80 seconds. Run it on an idle computer.
- `tests/unit/test_packaging.py`: reviewed dependencies, license notices, and a run without PyMuPDF.
- `research/phase0/compare_parsers.py` and `parser_probes.py`: head-to-head parser comparison (`PARSER_EVALUATION.md`).
- `research/validation`: both parsers on 54 real documents, plus table rows, reading order and OCR lines checked by eye (`PARSER_VALIDATION.md`). Rerun it after every parser change or upgrade.
- `research/layout`: layout of 52 real pages read by eye, compared with an older version, with tokens, time and memory (`LAYOUT_REPORT.md`). Rerun it after every change to `normalization`. The held-out and evaluation pages (`LAYOUT_VALIDATION.md`) are no longer unseen, so add new ones before the next layout change.
- `research/phase0/reference_check.py`: compares a PDF with an independent text version. It found one normalization defect and one PyMuPDF extraction defect that the other checks missed, so keep using it for parser changes.

Not covered yet: real three-column papers, non-English text, OCR of scanned pages, sustained fuzzing (short runs on damaged files found no crash), company 10-K filings, and the real documents on Linux or Windows (CI runs the generated tests there, see `PLATFORM_SUPPORT.md`).
