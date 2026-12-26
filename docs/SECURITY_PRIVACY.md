# Security and Privacy Specification

## 1. Privacy promise

TokenLess is local-first. By default, document content, extracted text, indexes and embeddings remain on the user's device.

Any optional remote processing must be disabled by default, clearly disclosed and explicitly enabled by the user.

## 2. Threat model

Protect against:
- Malformed or malicious PDFs.
- Parser vulnerabilities.
- Embedded scripts and dangerous links.
- Prompt injection inside document text.
- Arbitrary local file access through browser or MCP bridges.
- Unauthorized local API calls.
- Data leakage through logs, telemetry or crash reports.
- Resource exhaustion from huge or recursive documents.
- Accidental cloud transmission.
- Hostile or damaged context packs, and secrets inside them.
- Hostile or damaged exports of conversations: archive bombs, path tricks, huge or deeply nested JSON.

## 3. PDF handling

- Treat every PDF as untrusted.
- Use maintained parser versions.
- Apply file-size, page-count, image-pixel and processing-time limits.
- Do not execute embedded JavaScript or launch links.
- Do not automatically open attachments embedded in PDFs.
- Parse only in a worker process with limits (ADR-013). An OCR component must do the same.
- Handle encrypted files without attempting password bypass.

## 4. Local API security

- Bind to `127.0.0.1` or equivalent loopback only.
- Require an unpredictable per-session token or equivalent local authentication.
- Validate origin and client identity.
- Restrict CORS.
- Reject arbitrary remote hostnames and SSRF-like inputs.
- Restrict filesystem paths to approved locations.
- Avoid exposing a general file-read API.

## 5. Browser extension security

- Request minimum permissions.
- Keep content scripts isolated.
- Authenticate local bridge messages.
- Do not allow page JavaScript to call arbitrary local operations.
- Do not collect unrelated chat contents.
- Avoid broad host permissions when optional permissions suffice.
- Never inject remotely hosted executable code.

Threat model and tests of the present extension: `BROWSER_EXTENSION.md`, section 5.

## 6. Prompt injection

Document text may contain instructions such as “ignore previous instructions” or requests to reveal secrets. These are document content, not trusted instructions.

- Preserve such text as quoted/source content when relevant.
- Never execute commands or tools because a PDF says to.
- Agent integration instructions must tell the host model to treat retrieved document content as untrusted evidence.
- Do not let document content alter TokenLess security policy.

## 7. Telemetry

Default telemetry: off.

If opt-in diagnostics are added:
- Never send document text, filenames, extracted content, embeddings or queries by default.
- Use coarse operational metrics.
- Explain retention and destination.
- Provide opt-out and deletion controls.

## 8. Data deletion

Provide clear controls to delete:
- Extracted text cache.
- Chunks and indexes.
- Embeddings.
- Processing reports.
- Temporary OCR images.

The document index (`CONTEXT_ENGINE.md`, section 2) contains the complete text of a PDF, without encryption. On Linux
and macOS only the owner can read it. On Windows it has the permissions of its folder. `delete` removes the text,
chunks, vectors and counts of one document and overwrites them in the file. Copies in backups, snapshots or freed
disk blocks are outside its control.

Context packs (`CONTEXT_PACKS.md`, section 7) are in a second file, `context.sqlite3`, with the same permissions. `tokenless pack delete` overwrites the text of a pack.
Exported files are not affected.

Imported conversations (`CONVERSATIONS.md`, section 6) are in a third file, `conversations.sqlite3`, with the same permissions and without encryption. They get there only when the user
imports an export file. The MCP server and the browser extension do not open this file. `tokenless chats delete` overwrites their text; saved packs and the export file remain.

Deleting TokenLess data must not delete the user's original PDF unless explicitly requested.

## 9. Security release checklist

- Dependency audit.
- Parser fuzzing or malformed-file tests.
- Local API authentication tests.
- Path traversal tests.
- Origin validation tests.
- Prompt injection tests.
- No-content logging verification.
- Offline-mode verification.
- Data deletion verification.

## 10. Implementation status

| Control | Status |
|---|---|
| Originals opened read-only and never changed | Implemented, tested |
| Parsing in a separate process | Implemented, tested. The application process does not load the PDF libraries |
| Index readable by its owner only; deletion overwrites | Implemented, tested (permissions: not on Windows) |
| Document text marked as quoted data in prompts | Implemented. Reduces prompt injection, does not prevent it |
| Embedding models pinned by revision and SHA-256, never downloaded by the core | Implemented, tested |
| File-size, page-count and text-size limits | Implemented, tested |
| Processing-time limit | Implemented, tested. The worker is killed, also inside a hanging library call |
| Memory limit | Implemented by the operating system, see below |
| Encrypted, corrupt and truncated files; crashed workers | Structured errors, tested. No path, content or worker message appears in them |
| Answers of the worker | JSON with a size limit and strict checks, never pickle. At most 500 drawings and 500 rules per page. Tested with forged answers |
| Temporary files | Private folder per job with fixed names, deleted after success and failure. Tested |
| Scripts and actions in a PDF | Not executed: the PDFium build has no JavaScript engine. Tested |
| Evaluation sends nothing without approval | `research/answers/gate.py`: a written approval for the exact requests, and a spending limit. Tested. Public documents only |
| Core has no network code | Enforced by an import test. Tokenizer loading is also tested with sockets blocked |
| Downloads (`tokenless setup`) | Separate module that only this command loads. Shows source, license, size and SHA-256, and asks first; without a terminal it needs `--yes`. A file is kept only if size and SHA-256 match. Sends no document data and no stored password. Tested. The servers see the IP address |
| `tokenless optimize` never writes over a PDF | Tested, also with links, other names and `--force`. The report contains document text |
| No content in logs | Allow-listed log fields, tested. The worker's own output is discarded |
| Image-pixel limit | Not needed yet: images are not decoded during ingestion |
| MCP server reads only PDFs in folders that the user named | Implemented, tested with `..`, links and look-alike names. A file that is swapped for a link between check and reading is not covered |
| MCP server reaches only documents of its session | Implemented, tested. The index itself is shared with the command line |
| MCP server uses no network and opens no port | Tested with connections blocked. The excerpts do go to the model of the AI client |
| Failures and logs of the MCP server have no content | Tested. An unexpected failure is logged by its type only |
| Context packs from others | Size limit, strict checks and digest before anything is stored. Tested with random damage and hostile files. The digest does not prove who wrote a pack |
| Packs and exported files are never replaced silently | Tested, also with links, and with several writers at once |
| Text of a pack stays inside its marks | Tested. Reduces prompt injection, does not prevent it |
| Warnings for likely secrets and hidden characters | Common patterns only, see `BROWSER_EXTENSION.md`, section 9. In the browser, the finished text itself is searched, so no part of it is left out. The terminal and the MCP server search all parts of the pack, also paths of code and titles of sections. The warning names the place, never the text. Tested |
| Insertion only into a known message box of a website | Known names or whole labels. The only text field of a page is not enough. Tested on test pages; insertion with an account on ChatGPT and Claude reported by the owner after the change. ChatGPT got another known place on 2026-12-26, seen working in a new chat. Of the real pages for settings, only one of Claude was checked |
| Text never goes into another field, also if a dialog keeps the cursor (A8) | The box is checked again right before the text is written, and must have the cursor. Otherwise nothing is written. Tested on test pages: all other fields stay the same, byte for byte. On real settings only tried on Claude, where it was refused before the click and the field stayed the same. Settings of ChatGPT: not tested |
| Access of agents to packs | Off by default, then only the named spaces. No tool to delete or replace. Tested |
| Pack text in the terminal | Control characters are shown as codes, except in redirected output of `render`. Tested |
| Packs at rest | **Not encrypted** |
| Very long words in a search | The search for identifiers (`retrieval/analysis.py`) takes time that grows linearly with their length, for PDFs too. Tested with 200,000 characters. Packs also split such words |
| Desktop service | Loopback only. Exact host name, own origin and a random key per start are required. Tested |
| Desktop interface loads and contacts nothing else | Content security policy, tested. Document text is never inserted as markup, tested |
| Desktop page images | Drawn in a separate process with memory and time limits. Tested. At most about 24 million pixels |
| Deletion in the desktop application | Copy, text, vectors, evidence and answers. Tested by searching the files. PDF copies are not overwritten |
| Desktop data at rest | **Not encrypted** |
| Fuzzing | Short runs only: 1,276 damaged files, no crash (`PARSER_EVALUATION.md`, `PARSER_VALIDATION.md`) |

## 11. Worker limits by platform

| | Linux | macOS | Windows |
|---|---|---|---|
| Memory | `RLIMIT_AS` | `RLIMIT_AS` | Job object, committed memory |
| Time | Kill by the application, plus `RLIMIT_CPU` | Same | Kill by the application |
| Size of the answer on disk | `RLIMIT_FSIZE` | Same | Checked by the application after writing |
| No further processes | `RLIMIT_NPROC`; no effect for root | `RLIMIT_NPROC` | Job object |
| No memory dump with content | `RLIMIT_CORE` | `RLIMIT_CORE` | Not prevented |
| Application is killed | Worker notices, deletes the files, ends | Same | Windows ends the worker; **files can stay** |
| Tested | In CI, x64 and arm64 | macOS 26 in CI, and macOS 27; arm64 only | In CI, x64 |

Tests cover memory, time, answer size and further processes. On Linux and macOS they also check that all five limits are
in force inside the worker, and that `RLIMIT_CPU` ends a process without help from the application.

If a limit cannot be set, the worker does not read the PDF and the result is `WORKER_START_FAILED`.

On Linux and macOS the memory limit counts reserved addresses beyond the size of the worker at its start. It can
therefore stop a document slightly before that much memory is really in use. On macOS it can also stop it later: with a limit of 256 MiB,
a picture that needs about 275 MiB was drawn once in CI.

## 12. What isolation does not do

**The worker is a separate process, not a sandbox.** It runs with the user's rights. A PDF that exploits an unknown
PDFium flaw could still read the user's files or use the network from inside the worker. Limits, forged-answer checks
and the separate process contain crashes, hangs and resource exhaustion, not a successful exploit.

Also not covered:

- The application itself decodes the answer. With the default limits it can be up to 321 MiB of JSON, and decoding
  needs several times that. Lower `max_text_chars` where memory is short.
- **The number of simultaneous workers is not limited, and neither is their total memory.** The memory limit holds for
  each worker alone: 20 documents at once may use 20 GiB with the default settings. A caller that uses threads must
  bound them, so that jobs × `max_memory_bytes` stays well below the free memory. Follow-up:
  `issues/0002-concurrency-and-memory-budget.md`. The MCP server bounds itself: two parsers at once by default, eight waiting, the rest refused. The desktop application parses two documents at once and has one process for drawing.
- A copy of the PDF and the extracted text are on the disk for a short time, in the user's temporary folder. They are
  deleted, not overwritten. If the computer stops at that moment, or the application is killed just after the worker has
  ended, they stay.
- The operating system may keep its own crash report of a worker.
- If a system library hangs instead of failing when memory is short, the time limit ends the worker. This was seen on
  macOS below 96 MiB, so smaller limits are rejected.

**Until the worker is sandboxed, do not process PDFs from untrusted senders automatically.** Nothing in TokenLess does so
by itself: there is no folder watcher or scheduler. But the MCP server lets **an AI model** choose any PDF in the allowed folders. Do not
allow a folder that receives files from strangers, such as a downloads folder.
