# Embedding Validation

Does the small numpy encoder (ADR-016) give the same vectors as PyTorch? Measured on 2026-12-23 with PyTorch 2.16.0,
Transformers 5.27.1 and Tokenizers 0.23.3 on an Apple M1 Pro. Same weights, same windows, both models.

## 1. Result

**The numerical part agrees with PyTorch. The tokenizer differs in two rare cases.** The tolerances were fixed before
the first run: component error at most 1e-4, cosine at least 0.99999, score error at most 1e-4.

| 3,772 chunks, 5,938 vectors, 143 questions | bge-small | MiniLM |
|---|---|---|
| **Published tokenizer as it is** | **Outside tolerance** | **Outside tolerance** |
| Chunks with other token numbers | 7 | 7 |
| Largest component error; lowest cosine | 0.053; 0.960 | 0.052; 0.929 |
| Same first chunk; same first 20 | 143; 142 of 143 | 142; 141 of 143 |
| **Control tokens read as text** | **Within tolerance** | **Within tolerance** |
| Chunks with other token numbers | 0 | 0 |
| Largest component error; lowest cosine | 6.6e-7; 0.99999993 | 4.6e-7; 0.99999992 |
| Largest error of a score | 3.8e-7 | 6.1e-7 |
| Same first 20, in the same order | 143 of 143 | 143 of 143 |

Against PyTorch with 64 bits (205 windows), numpy is off by at most 4.1e-7 (bge) and PyTorch with 32 bits by 2.5e-7. So the
remaining differences are normal rounding.

## 2. The two differences

1. **Control tokens written in a document.** One paper prints `[CLS]` and similar words as text. The published tokenizer turns
   them into real control tokens. Ours reads them as ordinary text. All 7 failures come from this paper. Our behaviour is kept
   on purpose: text from an untrusted PDF should not be able to insert control tokens. A test protects it.
2. **Final Greek sigma.** Ours reads "ΟΣ" at the end of a word as `##ος`, the reference as `##ο ##σ`. No chunk of the corpus is
   affected. The models are for English. Not changed.

## 3. Limits

- One computer and processor type. Other BLAS libraries can round differently.
- The windows (254 tokens, step 200) are a decision of TokenLess. The usual library would cut long text off instead.
- It shows that the encoder is right, not that the models are good.

## 4. Repeat

```bash
cd research
../.venv/bin/python -m embedding_validation.export
../.cache/venvs/evaluation/bin/python -m embedding_validation.compare
```

The first step downloads two public files per model, at the pinned revision. The second works offline and takes about 100
seconds. Complete numbers: `research/embedding_validation/results.json`.
