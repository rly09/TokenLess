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

## 3. PDF handling

- Treat every PDF as untrusted.
- Use maintained parser versions.
- Apply file-size, page-count, image-pixel and processing-time limits.
- Do not execute embedded JavaScript or launch links.
- Do not automatically open attachments embedded in PDFs.
- Consider process isolation for parser/OCR components.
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

## 10. Implementation status (Phase 0)

| Control | Status |
|---|---|
| Originals opened read-only and never changed | Implemented, tested |
| File-size and page-count limits | Implemented, tested |
| Processing-time limit | Partial: checked between pages, so one hanging page is not interrupted |
| Encrypted, corrupt and truncated files | Structured errors, tested |
| Core has no network code | Enforced by an import test. Tokenizer loading is also tested with sockets blocked |
| No content in logs | Allow-listed log fields, tested |
| Parser process isolation and memory limit | **Not implemented**; first task of Phase 1 |
| Image-pixel limit | Not needed yet: images are not decoded during ingestion |
| Fuzzing | Short runs only: 1,276 damaged files, no crash (`PARSER_EVALUATION.md`, `PARSER_VALIDATION.md`) |

Until isolation exists, do not process PDFs from untrusted senders automatically.
