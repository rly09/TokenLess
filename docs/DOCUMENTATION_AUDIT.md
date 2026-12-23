# Documentation Audit (Phase 0)

Date: 2026-12-22. Scope: `AGENTS.md` and every file in `docs/`.

The vision and principles are consistent and sound. In particular, the docs already refuse to
equate Markdown with savings, or extracted-text tokens with provider usage. The issues below are
gaps and contradictions in the details.

## Needs a product decision

| # | Finding | Impact |
|---|---|---|
| 1 | **PyMuPDF licensing is not mentioned.** It is AGPL-3.0 or paid commercial. | A closed-source desktop app, SDK or extension companion cannot ship it for free. Decide before Phase 3. See ADR-008. |
| 2 | **No quality threshold exists** (open question 9), yet Phase 2 exits on "a predeclared threshold". | A proposal is in `TOKEN_BENCHMARKING.md`, section 9. |

## Contradictions

| # | Finding | Resolution |
|---|---|---|
| 3 | Header/footer removal and deduplication were called "lossless", while `AGENTS.md` requires a declared loss class. Removal is not lossless. | Classified as *reversible*. One copy stays in the output and every removal is in the audit trail (ADR-010). |
| 4 | The MVP includes retrieval, but Phase 1 does not. | MVP = Phase 1 + Phase 2. Stated in the roadmap. |
| 5 | The layout listed seven packages while asking to stay small. | One package with enforced module boundaries (ADR-009). |
| 6 | Count labels differed: "estimated" (API), "exact, estimated or provider-reported" (strategy). | `local_tokenizer_text_only` for local counts; `provider_reported` is reserved (ADR-011). |
| 7 | MCP `delete_document` has `delete_original_copy`, but the engine never stores or alters originals (ADR-003). | Recommend removing the parameter in Phase 3. |
| 8 | `profile` is an ingestion input in MCP, but `balanced` and `compact` describe query-time behavior. | Recommend moving it to retrieval in Phase 3. |
| 9 | `AGENTS.md` section 2 lists documents at the root; they are in `docs/`. `INDEX.md` linked to a missing `docs/AGENTS.md`. | Index fixed. `AGENTS.md` left unchanged for the owner to edit. |

## Unrealistic or unverified assumptions

| # | Assumption | Evidence |
|---|---|---|
| 10 | A matching local tokenizer exists for each model. | Anthropic documents a remote counting endpoint, not an offline tokenizer. Counting for Claude means sending the text, which needs consent. |
| 11 | Tokenizers work offline. | `tiktoken` silently downloads its vocabulary on first use. The adapter now blocks this. |
| 12 | Cleanup gives meaningful savings by itself. | Measured: 1-7% on real manuals and papers. Tables can grow. See `PHASE0_REPORT.md`. |
| 13 | Fewer tokens means lower cost. | Providers discount cached prompts. Sending different chunks for each question defeats prefix caching, so retrieval can cost more than a cached full document in long sessions. Phase 2 must model this. |
| 14 | PyMuPDF is a light dependency. | True up to 1.28.2. Version 2.x requires ONNX Runtime and a layout model (ADR-007). |

## Missing specifications

- "Confidence" is used throughout but never defined. Phase 0 uses explicit evidence rules instead.
  Retrieval confidence must be defined in Phase 2.
- Parser isolation was only "to consider". Phase 1 should make it a requirement: the current time
  limit cannot interrupt a page that hangs.
- Cached extracted text is as sensitive as the PDF, but at-rest protection is unspecified.
- Behavior for forms, annotations, attachments, hidden text and right-to-left scripts is undefined.
