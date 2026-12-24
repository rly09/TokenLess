# Development Roadmap

> A new order for the work after this point is proposed in [PRODUCT_ROADMAP.md](PRODUCT_ROADMAP.md) (2026-12-24). It is not approved yet.

## Guiding strategy

Build and validate the core engine before building many integrations. A working integration around an unproven optimizer only spreads technical debt.

The MVP described in the PRD is Phase 1 plus Phase 2.

## Phase 0 — Feasibility and benchmark foundation

**Status: complete except provider measurement**, which needs an API key and consent. See `PHASE0_REPORT.md`.

Deliverables:
- Select representative PDF fixtures.
- Define tokenizer measurement protocol.
- Compare PDF-native processing with extracted text where provider usage can be measured.
- Test PyMuPDF extraction quality.
- Record hardware and baseline timings.
- Verify licenses for candidate dependencies.

Exit criteria:
- Clear evidence of which document types produce removable noise.
- Known limitations documented.
- No unsupported universal savings assumptions.

## Phase 1 — Local PDF engine

Deliverables:
- Python package.
- PDF validation and extraction.
- Page-aware canonical blocks.
- Conservative normalization.
- Repeated header/footer detection.
- Markdown export.
- Token count report.
- CLI for local testing.

Exit criteria:
- Golden tests pass.
- Original file unchanged.
- Every exported block has provenance where possible.

Phase 0 already provides the package, extraction, blocks, normalization, header/footer detection, Markdown and token report as a tested prototype. Remaining work, in order:

1. Done: pypdfium2 is the default parser (ADR-008, `MIGRATION_REPORT.md`).
2. Done: a corpus of 54 real PDFs with recorded licenses, and a comparison of both parsers. Still to add: company 10-K filings, manuals and poor scans.
3. Done: the CI workflow passes on Linux, Windows and macOS (`PLATFORM_SUPPORT.md`).
4. Done: parsing in a worker process with hard time and memory limits (ADR-013), tested on Linux, Windows and macOS.
5. Built and passing CI, under review: columns, footnotes and captions (ADR-014, `LAYOUT_VALIDATION.md`). Still open: a test on real three-column papers, and the column step.
6. **Next:** add the CLI: `tokenless optimize FILE --out FILE.md --report FILE.json`, refusing to overwrite the source.

Before PDFs from untrusted senders are processed automatically, at the latest with the local service in Phase 3: sandbox the worker, so that it can neither read other files nor use the network. By then also limit simultaneous workers and their total memory (`issues/0002-concurrency-and-memory-budget.md`).

Separate from this list: OCR, including bitmap maths letters (`issues/0001-bitmap-glyph-recovery.md`).

## Phase 2 — Query-aware retrieval

**Status:** working prototype (`CONTEXT_ENGINE.md`), called "Phase 3" in the task that ordered it. On 92 test questions hybrid search kept 98.9 % of the evidence (97.8 % before a scoring correction) with 92 % fewer tokens than the extracted text (`RETRIEVAL_EVALUATION.md`). Open: ADR-015 to ADR-017 are proposed, the threshold is not approved, and **answers have not been evaluated**. That is the next step, before Phase 3:

1. Done: reference answers, evaluation framework, embedding validation, cost estimate (`ANSWER_QUALITY_EVALUATION.md`). No model has been called.
2. Done in part: a person reviewed 51 of the 143 references. The other 92, with 55 test questions, are not reviewed.
3. Open: the owner approves the pilot on the development questions, and then, separately, the test run.
4. Open: decide with the result whether the quality is sufficient, or whether more questions are needed.

Start here for savings: Phase 0 measured only single-digit reductions from cleanup on real documents, and the layout work changed token counts by less than 1 %. Keep notes and captions with the text they are linked to. Include prompt-caching costs in the comparison.

Deliverables:
- Chunking.
- Lexical retrieval.
- Optional local embeddings.
- Token-budget context assembly.
- Source page citations.
- Retrieval quality evaluation.

Exit criteria:
- Benchmark shows measurable context reduction.
- Quality retention meets a predeclared threshold.
- Low-confidence fallback works.

## Phase 3 — Local service and MCP

**Status:** the MCP server works over stdio (`MCP_SERVER.md`, ADR-022). On 2026-12-24 the owner put product development before the
evaluation of answers and excluded paid model calls, so items 3 and 4 of Phase 2 are on hold and answer quality stays unmeasured.
Next: `MCP_IMPLEMENTATION_PLAN.md`, Phase B. The skill for agents is written. Not started: the HTTP service.

Deliverables:
- FastAPI local service.
- Authentication and allowed paths.
- MCP server.
- Ingest, retrieve, report and delete tools.
- Agent skill/instruction package.

Exit criteria:
- Tested with one supported coding agent.
- Local-only behavior verified.
- Agent correctly cites pages and expands retrieval when needed.

## Phase 4 — First browser extension

Deliverables:
- Chromium extension.
- Local service bridge.
- One platform adapter.
- Safe upload detection.
- Supported replacement or fallback workflow.
- Compatibility tests.

Exit criteria:
- No false claim of interception.
- Original workflow remains available.
- Platform compatibility is documented.

## Phase 5 — Platform expansion

Add one host at a time:
- Additional browser AI platforms.
- Codex integration.
- Claude Code integration.
- Antigravity integration.
- Additional MCP-compatible clients.

Exit criteria for each:
- Official capability verified.
- Integration tested on supported versions.
- Clear automatic/manual behavior documented.

## Phase 6 — Desktop product and SDK

**Status:** started early, because the owner put the product first (2026-12-24). The application works on macOS from a checkout:
library, reader, search and evidence workspace (`DESKTOP_APP.md`, ADR-023, ADR-024).

Next, in this order:
1. Done: the tests of the service and the built package pass in CI on Linux, Windows and macOS with Python 3.11 and 3.15
   (2026-12-24, `PLATFORM_SUPPORT.md`).
2. Build an installer for macOS, and let some people use it with their own documents.
3. Automatic tests of the interface in a browser, in CI. They would also cover Linux and Windows, where it has never been used.
4. Check the window on Windows, then on Linux.
5. Choose and evaluate a local language model for answers.

Potential deliverables:
- Desktop packaging.
- Background service lifecycle.
- Model management.
- Public SDK.
- Enterprise policies.
- Additional document formats.

## Prioritization

Do not build all platforms simultaneously. Prioritize:
1. Core engine correctness.
2. Query-aware retrieval.
3. Token and quality benchmarks.
4. MCP integration.
5. One browser integration.
6. Platform expansion.
