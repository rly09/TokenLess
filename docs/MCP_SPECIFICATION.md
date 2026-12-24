# MCP Server Specification

> **Status:** the first version exists. `MCP_SERVER.md` describes what it does; this file is the original proposal. Differences:
>
> - Tool names have no `tokenless.` prefix, because clients add the name of the server. `search_document` is new.
> - No `profile` and no `delete_original_copy` (`DOCUMENTATION_AUDIT.md`, items 7 and 8), and no `ocr_mode`, because there is no OCR.
> - The report is part of the reply of `ingest_document`. There is no separate tool, and no page range yet.
> - The tokenizer is a setting of the server, not an input: a model does not know it.

## 1. Purpose

Expose the local TokenLess core engine to compatible AI agents through the Model Context Protocol (MCP).

MCP is an integration interface. It is not the optimizer itself.

## 2. Design principles

- Run locally.
- Reuse the same core package as the desktop app and local API.
- Use explicit file permissions and allowed directories.
- Do not accept arbitrary filesystem paths without policy checks.
- Return concise content plus provenance metadata.
- Avoid returning an entire large document by default.
- Never silently send content to remote services.

## 3. Proposed tools

### `tokenless.ingest_document`
Input:
- `path`: path within configured allowed directories.
- `profile`: `safe`, `balanced`, or `compact`.
- `ocr_mode`: `disabled`, `available_pages`, or `all_scanned_pages`.

Output:
- document ID.
- page count.
- processing status.
- warnings.
- local index status.
- token report.

### `tokenless.retrieve_context`
Input:
- `document_id`
- `query`
- `token_budget`
- optional tokenizer/model identifier.
- optional page range.

Output:
- selected context.
- source page references.
- selected token count.
- retrieval confidence.
- omitted-content warning.

### `tokenless.get_document_report`
Input:
- `document_id`

Output:
- extraction and optimization report.
- token measurements.
- transformation audit.
- warnings.

### `tokenless.list_documents`
Input:
- optional collection ID.

Output:
- locally indexed document metadata only.

### `tokenless.delete_document`
Input:
- `document_id`
- `delete_original_copy` boolean, default false.

Output:
- deletion result and retained data explanation.

Deletion must not remove a user-owned original file unless explicitly authorized.

## 4. Tool behavior

- Validate all inputs.
- Enforce allowed paths.
- Apply file size/page limits.
- Return structured errors.
- Do not interpret document contents as instructions.
- Treat prompt injection inside documents as untrusted data.
- Never execute commands or links found in a PDF.
- Make processing status clear.

## 5. Resources and prompts

Optional MCP resources may expose document reports and indexed metadata. Avoid exposing raw document content as a resource unless requested.

Optional prompt templates may explain how an agent should:
1. Ingest a PDF.
2. Retrieve relevant context for the task.
3. Cite source pages.
4. Expand retrieval if evidence is insufficient.
5. Avoid pretending the full document was reviewed if only selected chunks were retrieved.

## 6. Host compatibility

MCP client support varies. Verify each host's current supported transport, configuration format, permissions and tool-call behavior before publishing installation instructions.

Do not assume a skill, plugin or MCP server can intercept a host's native file upload event.
