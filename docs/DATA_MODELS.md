# Data Models

## 1. Document

```json
{
  "id": "document-id",
  "content_hash": "sha256",
  "original_name": "paper.pdf",
  "mime_type": "application/pdf",
  "page_count": 12,
  "created_at": "ISO-8601",
  "parser_version": "version",
  "status": "indexed"
}
```

Do not store original file bytes in the metadata database unless explicitly required by a user-approved cache policy.

## 2. Page

Fields:
- `document_id`
- `page_number`
- `has_selectable_text`
- `has_images`
- `requires_ocr`
- `extraction_status`
- `warnings`

## 3. Block

Fields:
- `id`
- `document_id`
- `page_number`
- `type`
- `text`
- `structured_payload`
- `bbox`
- `reading_order`
- `confidence`
- `source_offsets`
- `parent_id`
- `provenance`
- `transformations`

Implemented block types are heading, paragraph, list, table, rows (aligned text without rules), code, caption and footnote (`BlockType` in `models.py`).

### Links between blocks (implemented)

`OptimizedPage.footnotes`, one per note:
- `marker`: as printed, for example `12` or `*`
- `block_id`: the note
- `reference_ids`: blocks that refer to it. Empty if no reference was found
- `reference_line_ids`: source lines of the references

`OptimizedPage.captions`, one per caption:
- `label`: as printed, for example `Fig. 3`
- `kind`: `figure` or `table`
- `block_id`: the caption
- `target_bbox`: region of the figure or table, or nothing if none was found. Approximate for figures
- `target_ids`: blocks inside the region, such as the table or axis labels

Links stay on one page. Source pages also carry `drawings` (regions of images and shapes) and `separators` (short
horizontal rules). They are positions only, without image data.

## 4. Chunk

Implemented in `tokenless_core.chunking`. Fields:
- `order`: position in the document. `id` is derived from it and is valid for one index only
- `heading_path`: section titles, outermost first
- `spans`: parts of blocks, each with `block_id`, `page_number`, `kind`, `start`, `end`, `text` and `repeated`
  (a caption or table header that another chunk also has)
- `notes`: footnotes that the text refers to, as spans
- derived: `text`, `pages`, `search_text`

A chunk has no token count, because one index serves every tokenizer.

## 5. Transformation

Fields:
- `id`
- `type`
- `description`
- `loss_class`: `lossless`, `reversible`, `lossy`
- `confidence`
- `input_block_ids`
- `output_block_ids`
- `removed` and `inserted` (exact characters; sensitive, never logged)
- `parameters`
- `optimizer_version`

## 6. Retrieval result

Implemented as `ContextResult`. `to_dict()` gives:
- `status`: `ok`, `partial`, `budget_insufficient` or `no_match`
- `method`, `context`, `pages`
- `sources`: page, block and character range of every part of the context
- `omitted`: relevant chunks that are not in the context, with pages, relevance, reason and
  `outranks_selected` (a less relevant chunk is in the context)
- `duplicates`: repeated text that was left out, and the page where it was kept
- `tokens`: `tokenizer`, `count_type`, `document`, `context`, `prompt`, `budget`, `budget_needed`,
  `reduction_percent`
- `term_coverage`, `missing_terms` (word stems from the question), `whole_document`, `warnings`

The question is not stored or logged.

## 7. Token report

Keep separate metrics:
- `original_extracted_text_tokens`
- `normalized_text_tokens`
- `optimized_full_text_tokens`
- `selected_context_tokens`
- `query_tokens`
- `system_and_host_context_tokens` when known
- `provider_reported_input_tokens` when available
- `count_type`: `local_tokenizer_text_only` or `provider_reported`
- `tokenizer_id`
- `measurement_timestamp`

Never label extracted-text tokens as actual PDF upload tokens unless the provider confirms that accounting.

## 8. Context pack

Implemented in `packages/context`. Fields, limits and digest: `CONTEXT_PACKS.md`, section 4.

## 9. Conversation

Implemented in `packages/context`, module `conversations`. It is kept on this computer and is not part of a pack.

- Conversation: `id`, `platform`, `title`, `created_at`, `updated_at`, `hash`, `file`, `imported_at`, counts of messages, of other branches and of what was left out
- Message: `number`, `parent`, `main` (on the branch shown last), `role`, `created_at`, `model`, `source_id`, `parts`
- Part: `type` (`text`, `code`, `file`, `omitted`), `text`, `label`

## 10. Data retention

- Store only what is required for local indexing.
- Make cache retention configurable.
- Support per-document deletion.
- Explain whether deleting an index also deletes cached extracted text.
- Do not retain user content in telemetry.
