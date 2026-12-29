# UI/UX Specification

## 1. Design direction

The interface should feel like good equipment: sturdy, calm, fast and transparent. No noisy dashboards, gradients, neon effects or artificial AI decoration.

The brand, its reasons and its rules: `brand/README.md`. Colours, type, shapes and motion are in `brand/tokens.css`, the controls in `brand/controls.css`. The desktop
application, the side panel and the website share them, so change them there and run `scripts/build_brand.py`.

- **A plain document with marks in it.** The ground is white, or graphite in the dark theme. Lists are lines and not cards.
- **Yellow is a marker pen:** it lies on words that were found, quoted or connected with a source, and on nothing else.
- **Spruce is the logo and the one main action of a view.** The open place and the chosen row are grey, and the open place is also bold. Deleting is red.
- **Red needs attention,** and always has words beside it.
- **Quoted document text has a serif face.** The words of the application have a sans-serif one. Generated text is always labelled.
- Interfaces show the logo from `pannier.svg` and never draw or type it again.

`tests/unit/test_ui_colours.py` checks the contrast: 4.5:1 for text, also on a hovered or chosen row, and 3:1 for the border of a field.

## 2. Primary experience

### Desktop companion / web control panel
- Overview of local engine status.
- Recent documents.
- Processing queue.
- Token reports.
- Integration status.
- Privacy and storage settings.

The application in `packages/desktop` starts with library, reader, search and workspace (`DESKTOP_APP.md`). Token reports, integration
status and the document detail below are not built. The navigation is in a sidebar, with the collections under the library. In a window of 960 px or less it becomes a row at the top. The library lists documents with their first page.
A document opens beside the list, the search or the workspace.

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
Built (`BROWSER_EXTENSION.md`): packs and search, choosing with a budget, preview, copy, insertion with its states. Three steps lead through it: Packs, Choose, Preview. The bar below shows how full the budget is.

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
