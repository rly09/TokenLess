# Browser Extension Specification

## 1. Purpose

Provide a browser-based integration that detects supported document workflows and uses the local TokenLess engine before document content is submitted to an AI platform, where technically and contractually supported.

## 2. Reality check

There is no universal browser API that can safely and reliably intercept every AI platform's PDF upload pipeline. Platforms differ in upload UI, immediate upload behavior, file processing and internal APIs.

The extension must use platform-specific adapters and provide safe fallbacks. Do not promise universal transparent interception.

## 3. Initial supported platforms

Prioritize one platform at a time:
1. ChatGPT web.
2. Claude web.
3. Gemini web.
4. Additional platforms after compatibility and policy review.

Maintain a compatibility matrix with tested host, browser, version/date, upload behavior and fallback.

## 4. Desired user flow

1. User selects or drops a PDF.
2. Extension identifies a supported upload surface.
3. Extension displays a brief local-processing status.
4. Local engine extracts and optimizes the document.
5. Extension checks whether the host supports a safe text/context replacement workflow.
6. If safe, provide optimized content to the conversation.
7. If not, preserve the original upload and offer a user-controlled alternative.
8. Show token estimates and source references.

## 5. Integration modes

### Mode A: Supported replacement
Use only when the host's upload behavior can be reliably intercepted before submission and the host accepts the replacement representation.

### Mode B: Optimized context insertion
Insert relevant optimized text into the conversation with page references. The original PDF may remain attached. This can reduce unnecessary context only if the platform does not also process the original in a way that duplicates the same content.

### Mode C: Manual handoff
Provide copy/export actions when automatic behavior is not reliable.

## 6. Technical design

- TypeScript.
- WebExtensions APIs.
- Content scripts isolated per host.
- Background/service worker for orchestration.
- Native messaging or a narrowly scoped local bridge to the desktop engine.
- Explicit permission model.
- No broad host permissions unless justified.
- No collection of conversation contents.
- No remote analytics by default.

## 7. Security

- Validate message origin and extension sender.
- Authenticate local bridge requests.
- Restrict file access to user-selected files.
- Do not expose arbitrary local filesystem access to page scripts.
- Do not inject remote scripts.
- Keep host-specific DOM logic isolated.
- Never read unrelated conversation content.
- Avoid storing prompts or uploaded content in extension storage.

## 8. UX

- Small unobtrusive status indicator.
- Clear “processed locally” label.
- Show whether original PDF remains attached.
- Show estimated text-token reduction, not guaranteed billing savings.
- Explain when a platform's native PDF processing may still occur.
- Provide a one-click fallback to original upload.
- Include a per-site enable/disable setting.

## 9. Testing

- Test file input selection.
- Test drag-and-drop.
- Test immediate upload race conditions.
- Test multiple PDFs.
- Test cancel/retry.
- Test host UI changes.
- Test extension disabled and local service unavailable.
- Test that no file is uploaded to an unintended endpoint.
- Verify platform terms and policies before release.
