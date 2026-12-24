# Adaptive Context Engine

Given a PDF, a question and a token budget, the engine returns the passages that matter, with their pages, and
says what it left out. Results: `RETRIEVAL_EVALUATION.md`. Decisions: ADR-015 to ADR-017 (proposed).

## 1. Architecture

```text
PDF ── read once, SHA-256 ──> in the index? ── yes ─────────────────┐
                                  │ no                              │
                                  v                                 v
             ingest ─> optimize ─> chunking ─> SQLite index ─> DocumentIndex
             (frozen baseline)                                      │
                                                                    │  question
                              ┌───────────── retrieval ─────────────┤
                              │ BM25 │ semantic (optional) │ hybrid │
                              └──────────────────┬──────────────────┘
                                                 v
                    selection: relevance cut, duplicates, neighbours
                                                 v
                    budget: count the whole prompt with the model's tokenizer
                                                 v
             ContextResult: context, sources, omissions, tokens, warnings, status
```

| Module | Task | Depends on |
|---|---|---|
| `chunking` | Divides the optimized document into chunks | `models`, `serialization` |
| `indexing` | Stores chunks, terms, vectors and counts in SQLite; invalidation; deletion | `chunking` |
| `retrieval` | `Retriever` interface; BM25, semantic, hybrid | `chunking` |
| `retrieval.embeddings` | `EmbeddingProvider` interface; local numpy encoder | numpy, only when used |
| `selection` | Chooses chunks, renders them with pages, enforces the budget | `retrieval`, `tokenizers` |
| `engine` | `ContextEngine`: joins the steps | all of the above |
| `cli` | Local demonstration | `engine` |

The parser, its worker process and all normalization rules are unchanged. The core still has no network code, and
the default installation has no new dependency.

## 2. Index

- The file is read once and hashed. If an index with the same key exists, the PDF is not parsed.
- The key covers the content hash, parser version, optimizer version, chunker version, term analysis version and
  the limits, furniture and chunking settings. A change to any of them builds a new index.
- If a file at a known path has new content, the old index is deleted, unless another file still uses it. Paths
  are stored as SHA-256 only.
- The index contains the document's text. The folder is readable by its owner only, deleted rows are overwritten
  (`secure_delete`), and `delete` removes a document.
- Vectors are computed at the first semantic query and kept per model.

## 3. Chunks

Sizes are in characters, not tokens, so one index serves every tokenizer.

- A heading starts a new chunk, unless the current one is shorter than `min_chars`. A heading never ends a chunk.
- Chunks close at about `target_chars`, at a paragraph boundary. A paragraph that a page break interrupts stays
  whole up to `max_chars`. Longer paragraphs are divided between sentences.
- A table stays whole up to `max_chars`. Longer ones are divided between rows, and each part repeats the caption and
  the header row. Captions stay with their table or figure text.
- A footnote goes with the text that refers to it. Notes without a known reference stay at their place.
- Every span names its block, page and character range. Overlap is stored as ranges, so text that two selected
  chunks share is sent once.

Together the chunks contain every character of every block. A property test checks this.

## 4. Retrieval

- **BM25** is the default and always available. Terms are stemmed. Compounds such as `input-output` and `604-32-031`
  are found as a whole and by their parts, and so are identifiers such as `max_tokens`. Text in quotation marks must match exactly: chunks that contain it rank
  first, and a missing phrase is reported.
- **Semantic** uses any `EmbeddingProvider`. The supplied one runs small BERT models with numpy on the CPU. Long
  chunks are embedded in several windows, never cut.
- **Hybrid** joins both rankings by reciprocal rank, so their scores need not be comparable.

Each hit has a score and a relevance from 0 to 1 relative to the best hit for this question. Relevance is not a
probability.

## 5. Selection and budget

1. Take hits in order while their relevance is at least `min_relevance`.
2. Leave out exact repeats of text that is already selected, and record them. Similar text is never dropped.
3. Add the chunks next to the best hits (`expand_hits`), within their section, if they fit.
4. Render in document order, with page marks, section names and `[...]` where text is missing.
5. Count the finished prompt: instructions, question, page marks and text. Nothing is estimated by adding parts.

A chunk that does not fit is left out whole and listed. It is never cut. The result has a status:

| Status | Meaning |
|---|---|
| `ok` | Everything judged relevant is included |
| `partial` | Chunks above the low relevance limit did not fit. They are listed, with the budget that would hold them. **This is common and does not mean that the answer is missing** |
| `budget_insufficient` | Not even the best chunk fits. No context is returned, but the budget needed is |
| `no_match` | Nothing in the document matches the question |

`LOW_RETRIEVAL_CONFIDENCE` is a separate warning. It appears when important words of the question are
not in the selected text. With it, the whole document is returned if it fits. It misses about a third of the
questions that a document does not answer (`RETRIEVAL_EVALUATION.md`, section 11), so no warning is no guarantee.

Two details help to read a result. They change no selection:

- `missing_terms`: search terms of the question (word stems) that are nowhere in the context.
- `outranks_selected`, for each omitted chunk: true if a less relevant chunk is in the context, because it was
  shorter. Such an omission matters more than one from the end of the ranking. It is still common: on the development questions
  it occurred in 19 of 37 hybrid results, and the evidence was complete in all 19.

## 6. Token counting

A counter belongs to a model. Counters exist for OpenAI models with `o200k_base` or `cl100k_base`. Other models
get `TOKENIZER_UNAVAILABLE` (ADR-011). A caller can ask for `EstimatedCounter` explicitly. Its counts are labelled
`estimated` and a safety margin is kept.

## 7. Security

Document text is data. The prompt marks it as quoted material inside a delimiter that depends on the document's
hash, and tells the model not to follow instructions in it. This reduces the risk of prompt injection. It does not
remove it.

## 8. Use

```bash
.venv/bin/python -m tokenless_core ask FILE "question" --budget 2000 --method hybrid --model gpt-5 --data-dir .cache
```

Methods: `bm25` (default), `semantic`, `hybrid`. Hybrid with bge-small-en-v1.5 gave the best results. Other options:
`--json`, `--prompt`, `--estimate`, `--config FILE.toml` with the sections `[chunking]`, `[retrieval]` and
`[selection]`. Exit codes: 0 context found, 1 error, 3 no match, 4 budget too small.
