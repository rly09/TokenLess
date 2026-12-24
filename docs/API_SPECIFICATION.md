# Local API Specification

## 1. Purpose

Define a stable local API shared by desktop UI, browser extension bridge and other local clients.

The private routes of the desktop application (`DESKTOP_APP.md`) are not this API.

This is an initial contract proposal. Final routes and schemas should be versioned before public release.

## 2. Service requirements

- Bind to loopback only.
- Authenticate local clients.
- Restrict CORS/origins.
- Use request size and time limits.
- Do not expose a public unauthenticated service.
- Do not log document content.
- Provide health and capability endpoints.

## 3. Proposed endpoints

### `GET /v1/health`
Returns service status and core version.

### `GET /v1/capabilities`
Returns installed parsers, OCR availability, tokenizer adapters and supported operations.

### `POST /v1/documents`
Accept a user-selected PDF or a securely authorized local file reference. Returns a processing job/document ID.

### `GET /v1/jobs/{job_id}`
Returns status, progress stage and warnings.

### `GET /v1/documents/{document_id}/report`
Returns extraction, optimization and token report.

### `POST /v1/documents/{document_id}/retrieve`
Request:
```json
{
  "query": "What is the proposed method?",
  "token_budget": 2500,
  "tokenizer": "provider-model-id",
  "profile": "balanced"
}
```

Response:
```json
{
  "document_id": "local-id",
  "context": "Selected source content...",
  "selected_token_count": 2310,
  "count_type": "estimated",
  "tokenizer": "provider-model-id",
  "sources": [
    {"page": 4, "block_ids": ["b-12", "b-13"]}
  ],
  "warnings": [],
  "confidence": "medium"
}
```

### `DELETE /v1/documents/{document_id}`
Deletes TokenLess-managed index/cache data. Does not delete original user files by default.

## 4. Error response

Use a consistent structure:
```json
{
  "error": {
    "code": "PDF_ENCRYPTED",
    "message": "This PDF is password protected.",
    "stage": "validation",
    "retryable": false
  }
}
```

## 5. Versioning

- Prefix public local routes with `/v1`.
- Do not make breaking changes within a version.
- Keep MCP tool schemas aligned with core operations.
- Generate API documentation from validated schemas where possible.

## 6. File access

Prefer user-selected file handles or a secure bridge. Do not accept arbitrary paths from web page scripts. Enforce configured allowed directories for agent tools.
