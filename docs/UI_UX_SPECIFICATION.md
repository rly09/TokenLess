# UI/UX Specification

## 1. Design direction

The interface should feel like a serious developer utility: minimal, calm, fast and transparent. Avoid noisy dashboards, excessive gradients, neon effects and artificial AI decoration.

Use a restrained neutral palette, clear typography, compact data visualization and accessible contrast.

The logo, its rules and its files: `brand/README.md`. Interfaces show it from `tokenless.svg` and never draw or type it again. Shared
measures of the desktop application and the extension: controls are 32 px high; corners are 7 px (controls, rows), 5 px (inside a
control) or 10 px (boxes); lines between rows end where the text ends.
Both use the same colours, and `tests/unit/test_ui_colours.py` checks their contrast: 4.5:1 for text, also on a hovered or chosen row, and
3:1 for the border of a field.

## 2. Primary experience

### Desktop companion / web control panel
- Overview of local engine status.
- Recent documents.
- Processing queue.
- Token reports.
- Integration status.
- Privacy and storage settings.

The application in `packages/desktop` starts with library, reader, search and workspace (`DESKTOP_APP.md`). Token reports, integration
status and the document detail below are not built. Its rules: monochrome, light and dark, quoted document text in a serif face and
the words of the application in a sans-serif one, generated text always labelled.

### Document detail
- File name and page count.
- Extraction status.
- Original extracted text count.
- Cleaned text count.
- Optimized full-document count.
- Query-selected context count.
- Transformation list.
- Source page map.
- Warnings and confidence.
- Preview of optimized Markdown.

### Browser extension: side panel
Built (`BROWSER_EXTENSION.md`): packs and search, choosing with a budget, preview, copy, insertion with its states. Same rules and colours as the desktop application.

### Agent integration
Keep it mostly invisible during normal use. Provide concise status and source references rather than a large UI.

## 3. Key interaction states

- Idle.
- File selected.
- Validating.
- Extracting.
- OCR processing.
- Optimizing.
- Indexing.
- Ready.
- Partial result.
- Unsupported document.
- Local service unavailable.
- Error.
- Cancelled.

## 4. Token report language

Use precise labels:
- “Extracted text tokens”
- “Cleaned text tokens”
- “Selected context tokens”
- “Estimated tokens”
- “Provider-reported input tokens”

Avoid ambiguous labels such as “PDF tokens saved” unless provider accounting confirms the result.

## 5. Trust and transparency

Always disclose:
- Local vs remote processing.
- Whether OCR or local models were used.
- Whether the original PDF remains attached.
- Whether the full PDF may still be processed by the host.
- Which pages were selected.
- What content was omitted from the current context.

## 6. Accessibility

- Keyboard navigable.
- Screen-reader labels.
- No color-only status indicators.
- Respect reduced motion.
- Adequate contrast.
- Clear focus states.
- The focus is never lost: it stays on a control that is drawn again, and returns to where it was when a menu or document closes.
