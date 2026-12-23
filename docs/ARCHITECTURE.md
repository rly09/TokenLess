# System Architecture

## 1. Architectural overview

TokenLess uses a layered architecture:

1. Host adapters: browser extension, MCP, desktop UI and SDK.
2. Local orchestration/API: job lifecycle and permissions.
3. Core document pipeline: parsing, normalization, indexing and retrieval.
4. Measurement: tokenizer adapters and benchmark instrumentation.
5. Local persistence: metadata, cache and optional vector index.

The core must not depend on a specific host or model provider.

## 2. Logical architecture

```text
ChatGPT / Claude / Gemini / Codex / Claude Code / Antigravity / SDK client
                                |
                         Host adapter
                                |
                     Local API or MCP server
                                |
                      Document orchestrator
                                |
       +------------------------+-------------------------+
       |                        |                         |
   Parser layer            Optimizer layer            Retrieval layer
       |                        |                         |
 PDF text/layout         Cleanup/deduplication       Chunk search
 OCR adapter             Structure reconstruction    Token-budget selection
 Table extraction        Provenance mapping           Context assembly
       |                        |                         |
       +------------------------+-------------------------+
                                |
                       Token measurement
                                |
                  SQLite / local file cache / index
```

## 3. Core processing stages

### Stage A: Intake
- Validate file and compute content hash.
- Apply size/page/time limits.
- Detect encryption, malformed content and scanned pages.
- Create a processing job.

### Stage B: Extraction
- Extract text and layout by page.
- Extract tables and image references where supported.
- Record extraction confidence and warnings.
- Do not execute embedded scripts or follow PDF links.

### Stage C: Normalization
- Normalize whitespace and line breaks.
- Reconstruct paragraphs and headings.
- Identify repeated headers/footers.
- Preserve page and block provenance.

### Stage D: Optimization
- Apply only approved lossless transformations by default.
- Detect exact duplicate blocks.
- Optionally detect near-duplicates for review or query-time selection.
- Keep lossy summaries separate and labelled.

### Stage E: Indexing
- Split content into semantically coherent chunks.
- Store chunk text, page references and source offsets.
- Optionally generate local embeddings.
- Use lexical retrieval as a baseline and fallback.

### Stage F: Query-time context assembly
- Receive question and target token budget.
- Retrieve relevant chunks.
- Rerank if an available local model is enabled.
- Add adjacent context and required definitions.
- Count tokens using the selected tokenizer.
- Return context with provenance and confidence metadata.

### Stage G: Host delivery
- Return Markdown/plain text/structured content to adapter.
- Adapter uses supported host integration mechanism.
- If host cannot accept optimized content safely, do not claim replacement occurred.

## 4. Process boundaries

- Parsing is a library boundary.
- Optimization is a deterministic core boundary.
- Retrieval is a query-time boundary.
- Tokenizer is a provider-specific adapter boundary.
- Browser DOM manipulation is isolated from core.
- MCP is an interface, not the business logic.
- Skills are instructions, not the optimization engine.

### Implemented core modules (Phase 0)

```text
intake         read once, size limit, type check, SHA-256
  -> parsers        pypdfium2 adapter (ADR-008)
                    -> Document / Page / SourceBlock / Line
  -> normalization  furniture detection, reading order, line joining, block typing
  -> pipeline       per-page integrity check, audit trail, raw-text fallback
  -> serialization  plain text, Markdown
  -> reporting      token report, through the tokenizers interface
```

Dependencies point one way. Tests enforce that each PDF library is imported by its own adapter only, only
the tokenizer adapter imports tiktoken, and no core module imports a network library.

Everything currently runs in the caller's process. Phase 1 moves parsing into a worker process.

## 5. Local service model

Initial recommended model:
- One local process exposes a loopback-only API.
- Browser extension communicates with it using a narrowly scoped native messaging bridge or another secure, supported mechanism.
- MCP server invokes the same core package.
- Desktop UI calls the local API.
- The service binds only to loopback, uses an ephemeral authentication token, validates origins and rejects arbitrary remote hosts.

Do not expose an unauthenticated local HTTP service to the network.

## 6. Caching

Cache by:
- File content hash.
- Parser version.
- Normalization/optimization version.
- OCR/model version where relevant.
- Configuration fingerprint.

Query retrieval results should additionally include query and index version metadata. Avoid storing sensitive query text unnecessarily.

## 7. Failure handling

- Unsupported PDF: return actionable error.
- OCR unavailable: process text pages and mark image-only pages unavailable (`OCR_REQUIRED`), and pages that are mostly graphics (`OCR_RECOMMENDED`).
- Parser failure: preserve original and provide no optimized replacement.
- Low-confidence cleanup: retain original block.
- Retrieval confidence low: expand context or return full extracted text if budget permits.
- Host integration failure: leave original upload workflow intact.
- Local service unavailable: explain how to start/reconnect; do not silently upload elsewhere.

## 8. Scalability path

MVP: single-user local process and SQLite.

Later:
- Background job queue.
- Multiple document collections.
- Incremental indexing.
- Local model management.
- Team/enterprise policy controls.
- Optional remote deployment only as an explicit product mode.
