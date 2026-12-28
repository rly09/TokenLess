# Technology Stack

## 1. Principles

Choose boring, well-supported components. Keep the core portable, offline-capable and independent of a particular AI vendor.

## 2. Stack

Adopted in Phase 0: Python 3.11+, pypdfium2 5.16.0, tiktoken 0.14.0, pytest, Hypothesis, Ruff, mypy (ADR-007 to ADR-012). Other rows are plans to verify when their phase starts.

| Layer | Initial choice | Notes |
|---|---|---|
| Core engine | Python | Strong PDF/OCR/ML ecosystem |
| Local API for other clients | FastAPI | Planned. The desktop application has its own private service |
| PDF extraction | pypdfium2 5.16.0, with pypdf 7.4.2 and fontTools 4.69.1 for glyph names | Permissive licenses; notices must be shipped. See ADR-008 |
| Typeface | Anek Latin, variable, Latin letters only | SIL Open Font License 1.1; its text is shipped with it. `brand/README.md` |
| Parser comparison | PyMuPDF 1.28.2 | Development only, never shipped: AGPL or commercial license |
| Layout parsing | Docling, evaluated behind adapter | Use where layout fidelity is needed |
| OCR | Tesseract initially; evaluate PaddleOCR | OCR quality and local resource use matter |
| Chunking | Custom deterministic logic | Preserve page/block boundaries |
| Exact deduplication | Hashing | Safe for identical blocks |
| Near-duplicate detection | MinHash/SimHash optional | Candidate detection, not automatic deletion |
| Lexical search | Own BM25 and Porter stemmer | No dependency (ADR-015) |
| Evaluation only | PyTorch, Transformers, OpenAI and Anthropic SDKs | Isolated environment, never shipped: `requirements-evaluation.lock` |
| Embeddings | Optional: bge-small-en-v1.5 (MIT) or all-MiniLM-L6-v2 (Apache-2.0), run with numpy | ONNX Runtime has no wheel for Python 3.15 (ADR-016) |
| Vector search | Exact comparison in memory | One document has at most some thousand vectors |
| Metadata storage | SQLite | Local-first |
| Token counting | tiktoken `o200k_base` and `cl100k_base` | No offline tokenizer is documented for Claude; see ADR-011 |
| Browser extension | TypeScript + WebExtensions | Chromium first; prefer native messaging over a loopback HTTP port |
| Desktop app | Starlette 1.11.2, uvicorn 0.58.0 (BSD-3-Clause), plain JavaScript; optional pywebview 6.2.1 (BSD-3-Clause; needs bottle, proxy_tools and, on macOS, pyobjc, all MIT) | Separate package `packages/desktop` (ADR-023) |
| MCP server | Python MCP SDK 2.4.1 (MIT), stdio | Separate package `packages/mcp` (ADR-022) |
| Testing | pytest + browser integration tests | Include golden PDFs |

## 3. Technology decision cautions

- PDFium supplies positioned characters only. Lines, blocks and tables are built by our adapter.
- Docling and OCR frameworks can have significant installation size and resource requirements.
- Tokenizer packages differ by model/provider and may not exactly reproduce provider-side accounting.
- Embedding model selection must consider license, model size, language coverage and CPU support.
- Browser extensions cannot assume access to a platform's private upload APIs.
- MCP server transport and configuration should follow the current host's supported setup.

## 4. Suggested implementation order

1. Python core package.
2. PDF parser adapter.
3. Canonical document/block model.
4. Normalization and page provenance.
5. Tokenizer adapter and reports.
6. Query-aware lexical retrieval.
7. Optional local embeddings.
8. FastAPI local service.
9. MCP server.
10. Browser extension.
11. Desktop packaging.

## 5. Dependency policy

- Exact versions in the lock files, which development and CI use. Ranges in the packages, from the tested version to the next that may break (ADR-026).
- Review security advisories and licenses.
- Keep optional heavy dependencies behind extras.
- Do not download models automatically without clear disclosure.
- Provide CPU-only fallback.
- Record parser/model versions in benchmark outputs.
