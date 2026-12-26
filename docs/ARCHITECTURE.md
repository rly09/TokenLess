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
 OCR adapter (planned)   Structure reconstruction    Token-budget selection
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

- Parsing is a library boundary and an operating-system process boundary (ADR-013).
- Optimization is a deterministic core boundary.
- Retrieval is a query-time boundary.
- Tokenizer is a provider-specific adapter boundary.
- Browser DOM manipulation is isolated from core.
- MCP is an interface, not the business logic.
- Skills are instructions, not the optimization engine.

### Implemented core modules

```text
intake         read once, size limit, type check, SHA-256
  -> parsers        IsolatedParser: one worker process per document (ADR-013)
                      worker: pypdfium2 adapter (ADR-008)
                    -> Document / Page / SourceBlock / Line / Drawing
  -> normalization  furniture detection, reading order, page structure (notes, captions,
                      interrupted paragraphs), block typing
  -> pipeline       per-page integrity check, audit trail, raw-text fallback
  -> serialization  plain text, Markdown
  -> reporting      token report, through the tokenizers interface
```

Dependencies point one way. Tests enforce that each PDF library is imported by its own adapter only, only
the tokenizer adapter imports tiktoken, and no core module imports a network library. Downloads are in a separate module,
`tokenless_setup`, which only the command `tokenless setup` loads (ADR-025). The MCP server, the desktop application and the context packs import only
`tokenless_core` and `tokenless_core.integration` (`PYTHON_API.md`).

### Context packs

`packages/context` (`tokenless_context`) sits between the core and the hosts (ADR-027). It has the pack format, its storage and the text for AI tools. The command
`tokenless pack` and the MCP server use it. It takes ranking, budgets and token counts from the core.

`tokenless_context.conversations` imports, stores and searches exported conversations (ADR-035, `CONVERSATIONS.md`). Its importers for ChatGPT and Claude give one common model;
storage, search and packs do not know the platforms. Ranking is the BM25 of the core, with terms that are kept in the store.

### Layout stages

`normalization` works on positions and fonts that the parser reports. It never opens the PDF.

| Module | Task |
|---|---|
| `reading_order.py` | Finds gutters, divides the page recursively, orders the parts |
| `footnotes.py` | Finds notes and their references, moves notes to the end of their page |
| `captions.py` | Finds captions and gives each figure or table to one caption at most |
| `paragraphs.py` | Divides paragraphs at small indents; joins those that a column break, float or note interrupts |
| `structure.py` | Runs the last three in this order and maps their links to output blocks |

The stages divide, order and join blocks. They cannot add or remove text, and the integrity check in `pipeline`
runs after them. Without clear evidence they leave a page as the PDF orders it. Results: `LAYOUT_REPORT.md`.

### Worker process

Only parsing touches the PDF libraries, and only a worker process does that. The application process checks
the size and the `%PDF-` marker, and never loads the libraries. All other stages run in the application.

```text
application                                  worker (one per document)
  create private folder, write input.pdf
  start worker (spawn)            ---->      wait
  Windows: put it in a job object
  open the gate                   ---->      Linux, macOS: lower its own hard limits
  wait for its end, or the time limit        read and delete input.pdf, parse
                                             write result.json, end
  check and decode result.json    <----
  delete the folder
```

- The PDF and the result go through files, not pipes. The application reads only after the worker has ended,
  so a hanging worker cannot block it.
- The result is JSON, never pickle. Every value is checked (`parsers/_wire.py`, format version 2), and
  a page may report at most 500 drawings and 500 rules. File hash, size, parser name
  and all error texts come from the application, not from the worker.
- Each job has its own process and folder. `ingest` can be called from several threads. The caller decides
  how many jobs run at once; each may use up to `max_memory_bytes`, and there is no common limit yet
  (`issues/0002-concurrency-and-memory-budget.md`).
- `ingest(path, parser=PdfiumParser())` still parses in the calling process. Use it only for trusted files,
  tests and measurements.

Rules for applications:

- A script must call TokenLess under `if __name__ == "__main__":`. Python imports the main module again in
  every worker, so a main module that loads much makes each worker start later.
- Do not call it from a `multiprocessing.Pool`, whose processes may not have children. Use threads.
- A frozen Windows program (desktop packaging) must call `multiprocessing.freeze_support()` first. Not tested.

## 5. Local service model

Initial recommended model:
- One local process exposes a loopback-only API.
- Browser extension communicates with it using a narrowly scoped native messaging bridge or another secure, supported mechanism.
- MCP server invokes the same core package.
- Desktop UI calls the local API. Today it has a private service of its own (`DESKTOP_APP.md`), which is not meant for other clients.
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
- Worker failure (crash, time, memory, invalid answer): stop the worker, delete its files and return a structured error. There is no automatic retry and no fallback to parsing in the application.
- Low-confidence cleanup: retain original block.
- Retrieval confidence low: warn, and return the full extracted text if the budget permits.
- Budget too small for the best passage: return no context, and the budget that is needed. Text is never cut.
- Index damaged: return a structured error. Deleting the index is safe, because the PDF contains everything.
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
