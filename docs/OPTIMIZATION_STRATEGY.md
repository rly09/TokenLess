# Optimization Strategy

## 1. Objective

Reduce unnecessary input tokens while preserving the information needed for a given task.

Optimization must be evaluated on both token reduction and answer quality.

## 2. Critical distinction

Markdown is not inherently more token-efficient than plain text. The value comes from removing noise, preserving useful structure and selecting relevant context. A `.md` extension alone does not reduce tokens.

Likewise, extracting text from a PDF does not guarantee a reduction in the provider's actual PDF processing cost. Some providers process page images, extracted text or both. Each host/model must be measured independently.

## 3. Technique hierarchy

### Tier 1: Conservative normalization (lossless or reversible)

Each step declares its class; see ADR-010. Header/footer removal and hyphen joining are reversible, not lossless.

- Remove repeated page headers/footers only with strong evidence.
- Normalize excessive whitespace.
- Repair line breaks within paragraphs.
- Remove duplicated extraction artifacts.
- Normalize repeated page labels where they are clearly decorative.
- Preserve semantic boundaries and page references.

### Tier 2: Structured serialization
- Preserve headings and hierarchy.
- Serialize tables with explicit headers and row relationships.
- Preserve units, footnotes and captions. Footnotes move to the end of their page and stay linked. This changes the
  order only, so it is lossless.
- Keep equations in faithful text/LaTeX representation where possible.
- Use concise syntax only if meaning remains unambiguous.

### Tier 3: Exact deduplication (reversible; not implemented)
- Hash normalized blocks.
- Deduplicate exact duplicates only when provenance is retained.
- If a repeated definition is referenced later, retain a clear reference or repeat it when context requires.

### Tier 4: Query-aware retrieval
- Split content into coherent chunks.
- Retrieve by lexical relevance first.
- Add optional local semantic embeddings.
- Rerank and expand neighboring context.
- Preserve citations and source pages.
- Enforce a token budget.
- Include a fallback when confidence is low.

### Tier 5: Lossy compression (opt-in only)
- Summaries.
- Abstraction of repetitive explanations.
- Semantic merging.
- Omission of low-relevance sections.

These must be labelled lossy, reversible to the original source only through references, and evaluated against task-specific questions.

## 4. Techniques that are unsafe by default

Do not:
- Remove passages only because embeddings are similar.
- Replace a table with terse key-value text without preserving relationships.
- Remove examples that contain exceptions or edge cases.
- Remove mathematical derivations or assumptions.
- Remove citations, footnotes, units or qualifiers.
- Summarize legal/medical/financial/scientific content without explicit opt-in.
- Truncate to a token limit without warning.

## 5. Query-aware retrieval algorithm

Implemented in `CONTEXT_ENGINE.md`, except definitions in step 5. Steps:
1. Normalize query.
2. Retrieve candidate chunks with BM25 or another lexical method.
3. Optionally retrieve semantic candidates with local embeddings.
4. Combine and rerank candidates.
5. Add adjacent chunks and definitions referenced by selected chunks.
6. Count tokens with the requested tokenizer.
7. Select coherent chunks under budget.
8. Return source references, confidence and omitted-section notice.

Do not use an LLM for query preprocessing in the default local pipeline.

## 6. Token budget strategy

- Reserve budget for system instructions, user query and host-specific context.
- Do not assume the entire model context window is available to the document.
- Keep a safety margin for tokenizer differences and serialization overhead.
- Report selected document-context tokens separately from total prompt tokens.
- If the tokenizer is approximate, label the count approximate.

## 7. Preservation strategy

Every output chunk must link to one or more source blocks/pages. Keep original extracted blocks so the user can inspect or restore omitted content.

## 8. Quality fallback

If retrieval confidence is low:
- Increase candidate count.
- Expand neighboring context.
- Include relevant headings/definitions.
- Ask the host/agent to use the original document if necessary.
- Never claim a safe reduction when the evidence is insufficient.

## 9. Optimization report

Include:
- Original extracted text token count.
- Cleaned text token count.
- Selected context token count.
- Tokenizer/model identifier.
- Processing mode and transformations.
- Number of pages/blocks retained.
- Source page list.
- Warnings and confidence.
- Whether counts are exact, estimated or provider-reported.
