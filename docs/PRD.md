# Product Requirements Document (PRD)

## 1. Product summary

TokenLess is a local-first document optimization product. It processes PDFs and later other document formats before their contents are provided to an AI assistant or coding agent.

It aims to reduce unnecessary input context through extraction, cleanup, deduplication and query-aware retrieval, while retaining source references and answer quality.

## 2. User problem

Users upload long documents to AI systems without understanding the processing path or the amount of context consumed. Repeated questions may cause repeated document context to be processed. Extracted content can contain repeated headers, footers, broken lines and irrelevant material.

## 3. Product goals

- Provide a reliable local document pipeline.
- Measure extracted-text token counts.
- Produce structured, compact representations.
- Retrieve question-relevant content within a token budget.
- Preserve source page references.
- Offer integrations that fit host-platform capabilities.
- Prove optimization with benchmark data.

## 4. Non-goals for initial MVP

- Training a foundation model.
- Replacing ChatGPT, Claude, Gemini or coding agents.
- Guaranteeing interception of every upload on every website.
- Modifying the user's original PDF.
- Automatically summarizing all content.
- Sending documents to a hosted service by default.
- Claiming exact API billing savings from local token estimates.
- Supporting every file format in the first release.

## 5. Personas and user stories

### Developer using a coding agent
- As a developer, I want an agent to use a local document optimizer when I reference a large PDF.
- I want the agent to retrieve relevant sections rather than ingest the entire file repeatedly.
- I want page references so I can verify the answer.

### Student or researcher
- I want to add a PDF once and ask multiple questions.
- I want the app to show how much text was selected for each question.
- I want tables, equations and definitions preserved.

### Privacy-conscious user
- I want local processing by default.
- I want clear disclosure before any remote request.
- I want to delete the local index and cached files.

## 6. Functional requirements

### Document ingestion
- FR-001: Accept PDF files through a local interface.
- FR-002: Validate file type, size, page count and readability.
- FR-003: Preserve original files unchanged.
- FR-004: Detect whether a PDF has selectable text, scanned pages or mixed content.
- FR-005: Extract text with page-level references.
- FR-006: Detect tables, headings, lists and reading order where supported.
- FR-007: Report unsupported or partially processed pages.

### Normalization
- FR-008: Normalize whitespace and line wrapping conservatively.
- FR-009: Detect repeated headers and footers.
- FR-010: Detect exact duplicate blocks.
- FR-011: Preserve headings, paragraph boundaries and list hierarchy.
- FR-012: Preserve units, dates, negations, qualifiers, citations and equations.
- FR-013: Keep provenance from normalized blocks to source pages.

### Optimization
- FR-014: Support lossless cleanup separately from lossy compression.
- FR-015: Build searchable chunks with source references.
- FR-016: Retrieve relevant chunks for a user query.
- FR-017: Enforce a configurable token budget.
- FR-018: Include neighboring context when needed for coherence.
- FR-019: Avoid removing content solely due to semantic similarity.
- FR-020: Provide fallback to larger context or original extracted text if confidence is low.

### Measurement
- FR-021: Count tokens using a named tokenizer.
- FR-022: Distinguish estimated tokens from provider-reported usage.
- FR-023: Show baseline, optimized and selected-context counts separately.
- FR-024: Report processing time and quality warnings.
- FR-025: Do not claim actual provider savings unless measured from provider usage or a validated integration.

### Integration
- FR-026: Expose core functionality through a local API.
- FR-027: Expose document tools through MCP.
- FR-028: Provide agent instructions/skills for supported hosts.
- FR-029: Provide browser extension adapters incrementally.
- FR-030: Detect host incompatibility and use a safe fallback.
- FR-031: Require user confirmation for irreversible or externally visible actions.

### Privacy
- FR-032: Work offline after installation and local model download where applicable.
- FR-033: No document-content telemetry by default.
- FR-034: Clearly disclose optional remote model or service use.
- FR-035: Provide local cache/index deletion.

## 7. Non-functional requirements

- NFR-001: Local-first processing.
- NFR-002: Modular, testable engine.
- NFR-003: Bounded memory and CPU usage.
- NFR-004: Configurable file and page limits.
- NFR-005: Deterministic output for deterministic transformations.
- NFR-006: Clear errors and recovery.
- NFR-007: Maintainable host adapters.
- NFR-008: No dependency on one LLM provider.
- NFR-009: Accessibility and keyboard navigation in UI.
- NFR-010: Secure handling of untrusted documents.

## 8. MVP acceptance criteria

A release candidate must:
1. Process a representative text-based PDF locally.
2. Export structured Markdown with page references.
3. Remove repeated headers/footers only when confidence is high.
4. Show baseline and optimized token counts using the same tokenizer.
5. Retrieve relevant chunks for a query under a token budget.
6. Display source page references.
7. Preserve the original file.
8. Pass parser, cleanup, retrieval and privacy tests.
9. Report limitations for scanned, image-heavy and complex-layout documents.
10. Avoid unverified claims about savings.

## 9. UX requirements

- Make local processing status visible.
- Show which file is being processed.
- Explain what transformations occurred.
- Distinguish lossless cleanup from lossy summarization.
- Show source pages for retrieved content.
- Allow users to inspect optimized text.
- Offer an original-content fallback.
- Avoid fake precision in token savings.

## 10. Risks

- Host platforms may not permit reliable upload interception.
- Provider PDF pipelines may already extract text efficiently.
- Text token counts may not represent image/vision costs.
- Aggressive cleanup can damage meaning.
- OCR can introduce errors.
- Local embedding models can consume RAM and battery.
- Host UI updates can break browser adapters.
- Token savings may not translate directly to billing savings due to caching or pricing rules.

## 11. Launch criteria

Do not publicly claim a percentage saving until the benchmark protocol in `TOKEN_BENCHMARKING.md` has been completed and results are published with dataset details, tokenizer/provider, quality scores and limitations.
