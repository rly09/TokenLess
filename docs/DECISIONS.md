# Architecture Decisions and Open Questions

Record important decisions here. Add new entries rather than silently changing prior decisions.

## ADR-001: Local-first processing

**Status:** Accepted

**Decision:** Process documents locally by default.

**Reason:** Privacy, predictable data handling and reduced dependency on hosted preprocessing.

**Consequences:** Installation, model size, CPU/RAM and OS compatibility need careful management.

## ADR-002: One shared core engine

**Status:** Accepted

**Decision:** Browser, MCP, desktop and SDK integrations call the same core engine.

**Reason:** Avoid duplicated logic and inconsistent optimization behavior.

## ADR-003: Preserve original documents

**Status:** Accepted

**Decision:** Never modify or replace the original file on disk. Optimized representations are derived artifacts.

**Reason:** Reversibility, trust and evidence preservation.

## ADR-004: Conservative optimization by default

**Status:** Accepted

**Decision:** Lossless cleanup is the default. Lossy summarization or omission must be explicit and labelled.

**Reason:** Answer quality and user trust take priority over token reduction.

## ADR-005: Query-aware retrieval is a core capability

**Status:** Accepted

**Decision:** Support retrieval of relevant sections under a token budget.

**Reason:** For long documents and repeated questions, sending selected relevant context can reduce unnecessary input more meaningfully than file conversion alone.

## ADR-006: No universal upload interception claim

**Status:** Accepted

**Decision:** Each host adapter must document its actual capabilities and fallbacks.

**Reason:** Browser and agent platforms differ in upload pipelines and extension points.

## ADR-007: PyMuPDF 1.28.2, not 2.x

- Status: Superseded by ADR-008 for production. The pin still applies to development comparisons.
- Context: PyMuPDF 2.x requires ONNX Runtime, a layout-model package and six other packages. It could not be installed on Python 3.15 because ONNX Runtime had no wheel.
- Decision: Pin 1.28.2, the last release without dependencies, behind the `Parser` interface.
- Alternatives: 2.x (heavier, model-based layout); pypdfium2 (permissive license, more layout work); Docling (evaluate as an optional extra).
- Consequences: Small, deterministic install. Security fixes may stop reaching 1.x, so review this pin at every release.
- Date: 2026-12-22

## ADR-008: pypdfium2 is the PDF parser; PyMuPDF is development-only

- Status: **Accepted** by the project owner on 2026-12-23 (proposed 2026-12-22). Replaces the interim decision to develop on PyMuPDF.
- Context: PyMuPDF is licensed under AGPL-3.0 or a paid commercial license from Artifex. The owner intends a potentially commercial, closed-source product and prefers permissive dependencies, but not at the cost of extraction quality.
- Decision:
  1. pypdfium2 is the default parser and a production dependency, with pypdf and fontTools to read glyph names.
  2. PyMuPDF is not a dependency of any package or extra. Its adapter is `research/pymupdf_reference.py`, installed only through `requirements-comparison.lock`, for development comparisons. Take legal advice before any wider use.
  3. The `Parser` interface is unchanged. Only `parsers/pdfium_parser.py` may import pypdfium2, only `parsers/_glyph_names.py` may import pypdf and fontTools, and nothing in the core may import PyMuPDF. Tests enforce this.
  4. Distributions include `packages/core/THIRD_PARTY_NOTICES.txt`.
- Evidence: `PARSER_EVALUATION.md` and `PARSER_VALIDATION.md` (54 real documents, 2,099 pages).
- **Accepted exceptions.** The validation gate allowed no document to lose more than 0.5 points of word recall. The owner accepts these four:

  | # | Document | Loss | Cause | Real loss? | Guard |
  |---|---|--:|---|---|---|
  | 1 | arXiv 2109.03204 | 0.86 | Letters such as ℕ and 𝟙 in bitmap fonts that do not say which letter they are | **Yes**: 473 characters on 68 of 94 pages | Written as U+FFFD with `UNMAPPED_CHARACTERS`, never guessed. Recovery: `issues/0001-bitmap-glyph-recovery.md` |
  | 2 | arXiv 2405.05394 | 0.51 | `dt` and `dz` kept as words; the HTML has `d t` | No | Must stay one word |
  | 3 | NBS J. Res. 45, 255 (1950) | 3.62 | PyMuPDF splits OCR words ("t he"), so joined words count as lost | No | At least 18 of 29 lines read by eye must match (PyMuPDF: 15) |
  | 4 | NBS J. Res. 49, 409 (1952) | 5.25 | Same | No | At least 20 of 20 lines must match (PyMuPDF: 18) |

  These are the values at approval. Exceptions 3 and 4 have since dropped to 3.44 and 5.14 (`PARSER_VALIDATION.md`, section 8).

  Each has a test on a generated PDF, which always runs, and a test on the real document, which runs where the corpus has been downloaded. The acceptance covers these documents and causes only. A new document over the limit needs a new decision.
- Not covered by the evidence: **company 10-K filings** (SEC refuses automated downloads), Linux and Windows, languages other than English, and poor scans.
- Alternatives: release under an AGPL-compatible license; buy a commercial license; ship both parsers, which would not remove PyMuPDF's license question.
- Consequences: We maintain line, block and table building ourselves. The notices must be regenerated and reviewed at every upgrade. `tokenless_core.parsers.PyMuPDFParser` no longer exists. Get legal advice before the first release.
- Date: 2026-12-23

## ADR-009: One core package with enforced modules

- Status: Accepted
- Decision: `packages/core` contains intake, parsers, normalization, serialization, tokenizers and reporting. Split a module into its own package only when something needs to install it separately.
- Reason: Separate packages would add versioning work with no user yet.
- Date: 2026-12-22

## ADR-010: Loss classes and page integrity check

- Status: Accepted; refines ADR-004
- Decision: Whitespace, wrapping, ligatures and script marks are *lossless*. Header/footer removal and rejoining hyphenated words are *reversible*: recorded exactly in the audit trail, with one copy of header wording kept in the output. The default pipeline has no lossy step. A page whose characters cannot be fully accounted for falls back to raw text.
- Consequences: The audit trail contains document text and must be protected like the document. The check proves nothing was lost or added unrecorded; it does not prove correct order or spacing.
- Date: 2026-12-22

## ADR-011: Token counts and offline tokenizers

- Status: Accepted
- Decision: Counts name the tokenizer, its version and the model mapping, and are labelled `local_tokenizer_text_only`. The first adapter is `tiktoken` with `o200k_base`. Vocabularies are fetched explicitly and verified by checksum. A model without a local tokenizer returns `TOKENIZER_UNAVAILABLE`, never a substitute count.
- Consequences: There is no local count for Claude or Gemini models yet. Remote counting may be added later as an opt-in feature with a clear disclosure.
- Date: 2026-12-22

## ADR-012: Development baseline

- Status: Accepted
- Decision: Python 3.11 or newer; standard-library dataclasses for the core model; TOML configuration; pytest, Hypothesis, Ruff and strict mypy; exact dependency pins.
- Consequences: Validation libraries such as Pydantic arrive with the API in Phase 3. Tested platforms are listed in `PLATFORM_SUPPORT.md`.
- Date: 2026-12-22

## ADR-013: One spawned worker process per document

- Status: **Accepted** by the project owner on 2026-12-23
- Context: PDFium is a large native library that reads untrusted files. In the application process, a crash ends the application, a hang cannot be interrupted, and memory is unlimited.
- Decision:
  1. `IsolatedParser` implements the unchanged `Parser` interface and is the default of `ingest`. It starts one process per document with `multiprocessing` and the `spawn` method on every platform.
  2. The operating system enforces memory: resource limits on Linux and macOS, a job object on Windows. The application kills the worker at the time limit.
  3. The PDF goes to the worker, and the answer comes back, as files in a private temporary folder. The answer is JSON and fully checked.
  4. `PdfiumParser` can still be passed explicitly for trusted files, tests and measurements.
- Alternatives:
  - `fork`: faster, but unsafe in applications with threads, and not available on Windows. `forkserver`: not on Windows either.
  - A pool of reused workers: saves the start, but one document could affect the next, and memory limits would add up over time.
  - Pipes or pickle: a hijacked worker could block the application or run code in it.
  - Shared memory: avoids the temporary file, but needs manual clean-up after crashes.
- Consequences: Each document takes about 0.2 s longer (measured on an M1 Pro, `research/isolation/results/isolation.md`), but several documents can now be parsed at once. Scripts need a main guard. The worker is not a sandbox (`SECURITY_PRIVACY.md`, section 12).
- Known limitations, accepted with this decision (details in `SECURITY_PRIVACY.md`, sections 11 and 12):
  1. **The worker is not a security sandbox.** It has the user's rights to files and the network. PDFs from untrusted senders must not be processed automatically until it is sandboxed.
  2. **The number of simultaneous workers is not limited**, and neither is their total memory. The caller must bound it. Follow-up: `issues/0002-concurrency-and-memory-budget.md`.
  3. Memory exhaustion can appear as `WORKER_CRASHED`, because PDFium ends its process when it gets none.
  4. On Windows, temporary files can stay if the application is killed. On every platform they can stay if that happens in the moment after the worker has ended, or if the computer stops.
  5. The 54 real documents were checked on macOS arm64 only.
- Evidence: the tests pass on Linux, Windows and macOS (`PLATFORM_SUPPORT.md`). Not covered: the speed on Linux and Windows, macOS before version 26, and frozen programs.
- Date: 2026-12-23

## ADR-014: Layout from positions and rules, without a model

- Status: **Proposed**
- Context: Real documents showed mixed columns, footnotes in the middle of paragraphs, and captions without a relation to their figure.
- Decision:
  1. Columns, footnotes and captions are found by fixed rules on positions, fonts and drawing order. The result is the same every time.
  2. A rule acts only on clear evidence. Otherwise the order of the PDF is kept and nothing is linked. Unresolved links are reported as empty.
  3. Footnotes move to the end of their page. Captions and notes appear once in the text. Links are data next to the blocks.
  4. The parser also reports regions of drawings and short rules. The `Parser` interface is unchanged. The worker format is now version 2.
- Alternatives:
  - Layout models, such as Docling or PyMuPDF 2.x: likely better on unusual pages, but large, slower and harder to explain. They can still be added behind the `Parser` interface.
  - Notes directly behind their reference: closer to the text, but it interrupts sentences.
- Consequences: Parsing and optimizing take 13 to 28 % longer. On held-out pages, paragraphs, notes and captions improved, and reading order stayed the same after one regression was fixed. Limitations are in `LAYOUT_REPORT.md`, section 7.
- Evidence: 309 tests, CI on Linux, Windows and macOS, and 70 real pages read by eye.
- Review on 2026-12-23: **not recommended for acceptance as written.** On 18 new pages, links and paragraphs improved, but the column step made the order of two pages worse and none better. See `LAYOUT_VALIDATION.md`, section 7.
- Second review on 2026-12-23: **still Proposed.** On 34 pages of new papers the column step helped clearly, but 3 of 5 conditions were missed. The column cut and the merged paragraphs were fixed afterwards, and that needs new pages to judge. See section 8 there.
- Date: 2026-12-23

## ADR-015: Structural chunks, own BM25 and an SQLite index

- Status: **Proposed**
- Decision:
  1. Chunks follow sections, paragraphs, tables and sentences. Sizes are in characters, so one index serves every tokenizer.
  2. BM25 with a Porter stemmer is written in the core and is the default method.
  3. The index is one SQLite file. Its key covers the PDF content, parser, rules and index settings. The PDF is parsed once.
- Alternatives:
  - Fixed token windows: simpler, but they cut sentences and tables and tie the index to a tokenizer.
  - SQLite FTS5: has BM25, but less control over compounds, scores and phrases, and it is not in every SQLite build.
  - A search library or vector database: a large dependency for one document at a time.
- Consequences: The index holds the text of the PDF and needs the same protection. English only for now.
- Evidence: `RETRIEVAL_EVALUATION.md`. BM25 kept 91 % of the evidence in 2,000 tokens.
- Date: 2026-12-23

## ADR-016: Optional local embeddings, run with numpy

- Status: **Proposed**
- Decision:
  1. Semantic and hybrid search are optional (`tokenless-core[semantic]`). Without them nothing changes.
  2. Models are used through `EmbeddingProvider`. Two are reviewed, pinned by revision and SHA-256, and fetched only by an explicit script: bge-small-en-v1.5 (MIT) and all-MiniLM-L6-v2 (Apache-2.0).
  3. A small encoder in numpy runs them. Rankings are joined by reciprocal rank.
- Alternatives:
  - ONNX Runtime: faster, but no wheel for Python 3.15 on 2026-12-23.
  - PyTorch with sentence-transformers: the reference, but hundreds of megabytes.
  - Embedding APIs: would send document text away.
- Validation: agrees with PyTorch within rounding (`EMBEDDING_VALIDATION.md`).
- Consequences: Vectors take about 20 s for a 40-page document, once. numpy needs a different pin for Python 3.11.
- Evidence: on the test split, hybrid with bge-small kept 98.9 % of the evidence (97.8 % before ADR-021) against 91.3 % for BM25. Semantic search alone was not better than BM25, and MiniLM did not help at 2,000 tokens. Recommended: hybrid with bge-small where it is installed, else BM25.
- Date: 2026-12-23

## ADR-017: The budget covers the whole prompt, and nothing is cut silently

- Status: **Proposed**
- Decision:
  1. The finished prompt is counted: instructions, question, page marks and text, with the tokenizer of the target model.
  2. A passage is included whole or left out and listed. If not even the best one fits, no context is returned, only the budget that is needed.
  3. Only exact repeats are removed. Similar passages stay.
  4. An estimate is used only if the caller asks for it. It is labelled and keeps a margin of 15 %. This extends ADR-011.
- Alternatives: cutting the last passage to fit uses the budget fully, but can remove an exception or a unit.
- Consequences: Selection prefers recall, so prompts fill the budget and most results are `partial`.
- Date: 2026-12-23

## ADR-018: How answer quality is evaluated

- Status: **Proposed**
- Context: Evidence in the context does not prove a correct answer.
- Decision:
  1. Compare full text, full Markdown, truncation, BM25, semantic and hybrid on the unchanged test questions, with frozen references and one model.
  2. A judge from another provider checks each fact without knowing the arm. Numbers and pages are also checked without a model. A person reviews references before the test and grades a blind sample after it.
  3. The margin is 5 points, **provisional**. A result inside it is not proof of equal quality. Report the interval, a cautious limit, each document and all failures.
- Alternatives:
  - A margin of 2 points: needs about 800 questions.
  - Similarity to the reference text as the score: does not notice a wrong number or a missing exception.
  - The answer model as its own judge: likely to favour its own errors.
- Consequences: With 92 questions the result can be "inconclusive". Claude wrote the questions and references and would be the judge, so the review by a person is required. It covered 51 of 143 references on 2026-12-24; the other 92 are marked as not reviewed.
- Date: 2026-12-23

## ADR-019: Model calls only in research code, behind an approval for exact requests

- Status: **Proposed**
- Decision:
  1. Provider adapters live in `research/answers`. The core stays without network code and without a provider.
  2. A live run needs an approval written by the owner. It names the provider, model, hash of all requests and a limit in dollars.
  3. SDKs and PyTorch are installed only in an isolated environment.
- Alternatives: a library for many providers adds a large dependency and hides settings such as storage and caching.
- Consequences: Any change of a prompt needs a new approval.
- Date: 2026-12-23

## ADR-020: Explain `partial` and weak matches, do not tune them away

- Status: **Proposed**
- Context: `partial` appears for almost every question, and the confidence warning misses many unanswerable ones.
- Decision: Keep statuses and thresholds. Add `missing_terms` and `outranks_selected`. All 858 evaluation prompts are byte-identical before and after.
- Alternatives:
  - A higher relevance limit would make `partial` rare and lose evidence.
  - A limit on similarity separated answerable from unanswerable questions no better than the present signal.
- Consequences: The host still has to tell the model to decline if the text has no answer.
- Date: 2026-12-23

## ADR-021: Correct scoring errors openly

- Status: **Proposed**
- Decision: The question file stays frozen. A verified scoring error is corrected in a separate file that can only add alternative anchors. Old and new numbers are both published.
- Alternatives: leaving the error understates the search and names a wrong weakness. Editing the questions hides the change.
- Evidence: `RETRIEVAL_EVALUATION.md`, section 10.
- Date: 2026-12-23

## ADR-022: A separate MCP server package on stdio

- Status: **Proposed**
- Context: AI clients need the engine as tools. A model chooses the paths and may send many calls at once.
- Decision:
  1. `packages/mcp` uses the official Python SDK, pinned (2.4.1, MIT; its dependencies are MIT, BSD, Apache-2.0 or PSF). The core does not change and does not know it.
  2. stdio only. The client starts the server, so there is no port and no authentication.
  3. No file is readable until the user names a folder. Links are followed first and checked afterwards. Only documents ingested in the session can be asked about, because the index may contain others.
  4. Parsing and embedding run in a pool of two workers with a short queue, questions in another. Work goes on when a client gives up, and a repeated call joins it.
  5. The token budget covers the finished reply. Document text is sent as text only: a structured copy could reach the model twice.
  6. `auto` search is hybrid if the document is prepared for it, which happens unasked up to 200 passages. The reply names the method.
- Alternatives:
  - Writing the protocol ourselves: no dependency, but the protocol changes and has versions.
  - The SDK in the core: would give every user of the engine a web stack.
  - The current folder as the default: some clients start servers in `/`.
  - Semantic search always: about 0.1 s per passage, so minutes for a long PDF.
- Consequences: The SDK brings HTTP libraries that stdio does not use. IDs do not survive a restart. A cancelled parser runs to its limit.
- Evidence: `MCP_SERVER.md`, sections 5 and 6.
- Date: 2026-12-24

## ADR-023: The desktop application is a loopback service with a web interface

- Status: **Proposed**
- Context: Users need a library, reader and search. The engine is Python, dependencies should be permissive, and Python 3.11 and 3.15 must work.
- Decision:
  1. A separate package `packages/desktop`. The core does not know it.
  2. A local Starlette service with plain JavaScript modules and no build step. Both server packages are already pinned for the MCP server.
  3. pywebview (BSD-3-Clause) shows it in the web view of the system. It is optional; without it the browser is used.
  4. The service needs a random key per start, an exact host name and the same origin.
  5. Pages are drawn by PDFium in one persistent process with the limits of ADR-013. The application never loads PDFium.
  6. The library keeps its own copy of each PDF and its own index.
- Alternatives:
  - PySide6: one language and native controls, but LGPL, and a large download.
  - Tauri: small installers, but Rust, a second language and a bundled Python process. It could later show the same service.
  - Electron: the same web view everywhere, but large, and a second runtime.
  - PDF.js: would parse untrusted PDFs in the window without our limits, and differ from the engine's text.
  - Linking to originals: saves space, but citations break when a file changes.
- Consequences: The disk holds each PDF twice. pywebview is only distributed as source for one dependency (`proxy_tools`), so CI does not
  install it, and the window is tested by hand. Whether it can be packaged on Windows and Linux is not known.
- Evidence: `DESKTOP_APP.md`, section 6. CI confirms the service, not the window, on Linux and Windows (`PLATFORM_SUPPORT.md`).
- Date: 2026-12-24

## ADR-024: The workspace shows evidence; answers need a local model

- Status: **Proposed**
- Context: A chat is wanted, without paid services or keys. The quality of answers from selected context is not measured.
- Decision: Every question returns quoted passages. An `AnswerProvider` can add a generated answer, which is stored and shown apart from
  the evidence with the name of its model. None is included. Deleting a document deletes answers that used it.
- Alternatives:
  - Shipping a small model now: gigabytes to download, and an unmeasured quality.
  - Joining sentences to something that looks like an answer: would present extraction as understanding.
- Consequences: Until a model is chosen and evaluated, the workspace is a search with a token budget, not a chat.
- Date: 2026-12-24

## ADR-025: Two public modules, and downloads outside the core

- Status: **Proposed**
- Context: Two adapters used 13 internal modules, so any change in the engine could break them. An installed package told users to run
  scripts that it did not contain. The core must not have network code (ADR-008, 009, 011).
- Decision:
  1. `tokenless_core` is for applications, `tokenless_core.integration` for adapters. Everything else is internal. Tests fix the names, keep the
     adapters to these modules, and require documentation.
  2. `tokenless setup` downloads the tokenizer and the model. Its code is a second module, `tokenless_setup`, in the same package. The rule and
     the test for the core stay as they were.
  3. It shows everything first and needs a yes. Without a terminal it needs `--yes`, so that an agent does not download by accident.
- Alternatives:
  - A download module inside the core: needs an exception in the network test.
  - A separate package: one more thing to install, for the first command that a user needs.
  - Downloading at first use: hidden network access.
- Consequences: Old import paths still work, without a promise. `requests` is now a direct dependency; tiktoken needed it already.
- Evidence: `tests/unit/test_public_api.py`, `tests/unit/test_commands.py`.
- Date: 2026-12-24

## ADR-026: Version ranges in packages, exact versions in lock files

- Status: **Proposed**
- Context: Exact versions in a library prevent installing it next to others and block security updates. The quality of extraction was measured
  with exact versions only.
- Decision: The lowest version is the one in `requirements-dev.lock`, with which all tests ran. The limit is the next version that may break the
  interface. For tiktoken it is narrow: with other names for its cache files it would download by itself. A test keeps ranges and lock in step.
- Consequences: A user can get a newer PDFium than the tested one, and its text can differ. Results name the parser version, and the index is
  rebuilt when it changes. The clean installation in CI uses the newest allowed versions, so it finds breaks. It does not measure quality.
- Date: 2026-12-24

## ADR-027: Context packs in a package of their own

- Status: **Proposed**
- Context: A task should move between AI tools. Terminal, MCP server and later the browser need the same packs. The core is about documents.
- Decision:
  1. `packages/context` contains format, storage, rendering and the command. It uses only the public interface of the core. The core does not know it.
  2. `tokenless` finds commands of other packages through the entry point group `tokenless.commands`. They cannot replace a command of the core.
  3. The MCP server gives access to packs only with `--packs SPACE`. Agents add revisions. They cannot delete or replace.
  4. TokenLess calls no model to condense a chat. The user's own AI fills in a form, and the entries are marked as written by a model.
- Alternatives:
  - In the core: mixes tasks and chats into the document engine.
  - In the MCP package: terminal and browser would depend on MCP.
- Consequences: The core needed no change in ranking, selection or counting. The document service stays in the MCP package until the browser host needs it (M3).
- Evidence: `tests/unit/test_context_*.py`, `tests/integration/test_mcp_packs.py`.
- Date: 2026-12-24

## ADR-028: Format and storage of context packs

- Status: **Proposed**
- Context: Packs are kept, sent to others and read by programs in other languages. They can be damaged or hostile.
- Decision:
  1. One JSON file with a version, a JSON Schema and strict checks. Readers keep what they do not know in 1.x and refuse 2.x.
  2. The digest covers everything except itself, over canonical JSON (RFC 8785) without fractions, so JavaScript can repeat it. It is not a signature.
  3. Statements and quotes are separate lists. Only the engine creates quotes from a PDF.
  4. Markdown is an output, not a part of the file. A copy inside the JSON could disagree with the entries.
  5. Packs have a database of their own. It is never dropped. Every change is a new revision, and an import never replaces without a request.
- Alternatives:
  - ZIP with several files: needs protection against path tricks and archive bombs, and cannot be pasted.
  - PAM 1.0 or OMP 2.0: no requirements or decisions, and no known use.
  - Signatures: need keys and trust between people. Can be added in 1.x.
- Consequences: Earlier revisions are not kept as a whole; replaced entries stay visible. The database is not encrypted.
- Date: 2026-12-24

## ADR-029: Fewer CI jobs on pull requests, all jobs on merges

- Status: **Accepted** on 2026-12-24
- Context: The included GitHub minutes were almost used up. macOS jobs, at about ten times the price of Linux, were 67% of the cost. Runs were repeated for changes of text only.
- Decision:
  1. Pull requests, and manual runs by default, test each operating system once and both Python versions, and install the packages on Linux and Windows. A push to `main` runs all 15 jobs of before.
  2. Lint and types run first. The other jobs start only if they pass.
  3. If the same files have already passed, the other jobs are skipped. `docs/*.md` (except `PYTHON_API.md`), `README.md` and `AGENTS.md` do not count, because no test and no package reads them. A pass of a pull request never counts for `main`.
  4. A manual run with the scope `full` runs all jobs and is never skipped.
- Alternatives:
  - Path filters of GitHub: they compare the whole pull request, so a commit of text in a pull request with code would still run everything.
  - No macOS on pull requests: cheaper, but a problem there would be found only after the merge.
- Consequences: A problem only on Windows with Python 3.11, macOS with Python 3.15, or in the clean installation on macOS is found at the merge, unless a full run is started before. A test that reads another document must add it to `TESTED_DOCS` in `scripts/ci_plan.py`.
- Evidence: applied to the 33 runs until then, these rules would have cost about 54% less. This is a calculation, not a measurement.
- Date: 2026-12-24

## ADR-030: Browser extension as a panel behind one interface

- Status: **Proposed**
- Context: The extension must reach stored packs through the installed TokenLess and later insert text into several websites. Websites change, and their terms forbid automated reading.
- Decision:
  1. Manifest V3 and TypeScript, in `apps/extension`. No user interface framework and no package at run time.
  2. The panel knows only the interface `ContextService`. Opened files answer it now, the local service later.
  3. The connection will be native messaging, with one extension ID in the registration. No local HTTP port.
  4. Each website gets an adapter of its own, which runs only after a click on "Insert", with a permission for that one site. No script stays in a page, no conversation is read, and nothing is sent.
  5. Permissions are added with the feature that needs them. The prototype has `sidePanel` and `storage`, and a security policy without any connection.
  6. Text can be copied from the preview only, so that the user has seen it.
- Alternatives:
  - A framework such as React: more code in a small panel, and one more thing to review.
  - All permissions from the start: more warnings for the user, without a use.
- Consequences: Pack files must be opened again after the panel closes, until the service is connected.
- Evidence: `apps/extension/test`. Point 3 was built with ADR-032. Point 4 was built with ADR-033.
- Date: 2026-12-25

## ADR-031: Layout of packs in TypeScript, until the service is connected

- Status: **Superseded by ADR-032.** The TypeScript layout was removed on 2026-12-25
- Context: The roadmap forbids pack rules and counting in the extension. Without the host there would be no preview and no budget to try.
- Decision:
  1. The prototype repeats the layout of `render_pack`, the estimate of tokens and the patterns of `caution.py`. It does not repeat ranking or selection: the user chooses, and the search is a plain filter.
  2. The rules of the format come from the JSON Schema of the package.
  3. Cases written by Python are tested on both sides, character by character.
  4. The layout is removed when `pack.render` of the host exists.
- Alternatives:
  - Build the host first: the owner asked for the panel first.
  - Python in the browser through WebAssembly: large, and not tried.
- Consequences: Until then a change of the layout needs a change in two places. The test in Python fails if the cases are not written again.
- Date: 2026-12-25

## ADR-032: The browser starts TokenLess through native messaging

- Status: **Proposed**
- Context: The panel needs stored packs, search, text and counts without a second implementation, and without giving websites a way in.
- Decision:
  1. The browser starts `tokenless_context.browser.host` for one extension ID. The program reads only, has six methods, and none takes a path.
  2. The panel connects directly. The service worker has no listener for messages. This changes the plan of the roadmap, where it passes messages on.
  3. `render_selected` and `PackIndex` are public in `tokenless_context`. The host has no rules of its own. `render_pack` gives the same text as before.
  4. Search across packs is the BM25 of the engine over all parts together, then parts that contain every word letter by letter.
  5. A fixed `key` in the manifest gives the ID. One constant in Python repeats it, and a test compares them.
  6. The panel sees all spaces. Opened files stay in the memory of the program.
  7. The host is part of `packages/context`, not a package of its own, and is started with `python -P -m`. The registration writes down the data folder, because a browser does not know the variables of a terminal.
  8. macOS only until other systems are tried. `install` refuses there.
- Alternatives:
  - HTTP on 127.0.0.1: an open port, a secret to store, protection against requests from pages, and a program that must already run.
  - Messages through the worker: one more place that receives messages, without a use.
  - A folder for Brave: Brave did not read its own folder in the trial.
- Consequences: The panel needs an installed TokenLess. A program of the same user can read the packs anyway; this is not a border.
- Evidence: `tests/unit/test_browser_host.py`, `tests/unit/test_context_selection.py`, `apps/extension/test`.
- Date: 2026-12-25

## ADR-033: Insertion after a click, with one permission for each website

- Status: **Proposed**
- Context: Context should get into the message box of ChatGPT and Claude without a broad permission, without reading conversations and without sending anything.
- Decision:
  1. `chatgpt.com` and `claude.ai` are optional permissions, asked for one by one in the click. The user names the website the first time, because the browser hides the address of a tab without a permission.
  2. No content script. One function is run in the page for each request, and returns one word from a fixed list.
  3. While a preview is shown, the panel looks in a website that was allowed whether there is a message box. "Insert" is off without one.
  4. An editor gets the text as a paste, a text field as typed text. Never Enter, never a click.
  5. A box with text is changed only after "Add below" or "Replace all".
  6. A box must be the only one that fits. Otherwise nothing is inserted.
  7. The result is compared in the page. The panel says "Inserted" only if every letter is there.
  8. If the text of the box changes between the look and the insertion, nothing is inserted and the user is asked.
- Alternatives:
  - `tabs` or `activeTab` to know the address earlier: the first can see every address, the second gives access to any page after a click on the icon.
  - Asking for both websites at once: more than is needed.
  - Using the inside of the editors from the page's own code: exact, but depends on hidden parts of the websites and runs together with their code.
  - Typing line by line: a line end can send the message.
- Consequences: One more click the first time. A changed website can need a new release.
- Evidence: test pages with simulated permissions, `apps/extension/test/insert.ts`; ChatGPT signed out, `live.ts`; ChatGPT and Claude signed in, with the real question for the permission, checked by hand by the owner on 2026-12-25 in Chrome 159. The table is in `BROWSER_EXTENSION.md`, section 8.
- Date: 2026-12-25

## ADR-034: Gemini and Perplexity, known message boxes only, and a cut text is a failure

- Status: **Proposed**
- Context: Phase 5 adds two websites to ADR-033. Both have text editors that are not for messages: Gems, Canvas, projects, automations. On the real Gemini, a long context was cut off, and the panel called it "Inserted, with differences".
- Decision:
  1. Everything of ADR-033 stays. Each website has a file and a permission of its own: `https://gemini.google.com` and `https://www.perplexity.ai`.
  2. An adapter can set `onlyKnown`. Then the general search for "the only text field of the page" is left out. Gemini and Perplexity set it; ChatGPT and Claude keep the search. **Changed on 2026-12-25 after the audit (A1): the general search and `onlyKnown` were removed. All four websites accept known message boxes only.**
  3. The comparison also looks for the end of the text. If the beginning is there and the end is not, the panel says "Only a part was inserted". This is for all four websites. An insertion that is complete gives the same answer as before.
  4. The limits of the websites are not written into the extension, because they are not documented and may depend on the account.
- Alternatives:
  - The general search for all: finds more after a change of a website, but could write into the instructions of a Gem.
  - Pasting HTML into Gemini, so that no list is made: spaces at the beginning of lines of code would have to be replaced by other signs.
  - Taking a cut text out again automatically: would change the box a second time without a choice.
- Consequences: If a website renames its message box, the panel says "Composer unavailable" until there is a new release. Copying works.
- Evidence: test pages with Quill and Lexical, `apps/extension/test/insert.ts`; both real websites without an account, `live.ts`; with an account checked by hand by the owner on 2026-12-25. Table: `BROWSER_EXTENSION.md`, section 8.
- Date: 2026-12-25

## ADR-035: Imported conversations in a file of their own, ranked by the engine

- Status: **Proposed.** Implemented and reviewed on 2026-12-26
- Context: M4 imports official exports of ChatGPT and Claude. They are private, can be larger than the memory, come without a description of the format, and are trees. The roadmap planned one database with the packs and a worker process.
- Decision:
  1. Only the two formats of the roadmap, recognised by structure. Everything else is refused.
  2. The export is cut into conversations by a small scanner, and one at a time is given to `json`. Nothing is unpacked to the disk. A damaged file imports nothing.
  3. **A file of its own**, `conversations.sqlite3`. The file of the packs keeps its format, so M2 and M3 are not touched, and a program that may read packs does not get private chats with it.
  4. **No worker process.** The process protects against a parser in C for PDFs. Here only `zipfile`, `zlib` and `json` of Python are used, and the limits bound the memory.
  5. All branches are stored, marked and numbered after the main one. The roadmap wanted only a count of the others; without them a decision could not be found again.
  6. The BM25 of the core ranks. The terms of each message are stored, so that a search reads only the terms of the question. No change in the core: C1 and C3 are not needed for this.
  7. A chosen message becomes quoted evidence with its speaker, never a statement. The text of an attached file is a quote of its own.
- Alternatives:
  - FTS5 of SQLite: a second search engine with another order of results.
  - An index in memory, as for packs: about 0.3 s for each MB, again for every command.
  - Each conversation as a document of the engine: the selection adds neighbours and page marks that make no sense for messages (B1, B2).
- Consequences: The stored terms make the file about three times as large as the export. A new version of the engine's analysis makes them again at the next search.
- Evidence: `tests/unit/test_conversation_import.py`, `test_conversation_store.py`, `test_conversation_cli.py` and `tests/integration/test_conversation_isolation.py`, 139 tests with made-up files; measurements in `IMPLEMENTATION_ASSESSMENT.md`, section 15. Real exports of ChatGPT and Claude: **not yet validated**.
- Date: 2026-12-26

## ADR-036: TokenLess is under the MIT license

- Status: Accepted by the owner
- Context: The repository had no license, so nobody else could use, change or share the code. The website presents TokenLess as open source.
- Decision: MIT, in `LICENSE`, for everything in the repository that TokenLess wrote. Dependencies keep their own licenses.
- Alternatives: Apache-2.0, which adds a patent grant. No license, with the website saying so.
- Consequences: Others may also use TokenLess in closed products. Versions that are published under MIT stay under it, even if later ones get another license. Contributions need the consent of their authors for that.
- Date: 2026-12-27

## ADR-037: The product is called Pannier

- Status: Accepted by the owner's request for a new brand. The name still needs a trademark review (question 10)
- Context: The name TokenLess described one effect, fewer tokens. The product now carries goals, decisions and sources from one AI tool to another, and stays on the computer of the user. The old look was black and white, and said nothing about that.
- Decision:
  1. The product is called Pannier, with the line "Pack once. Clip onto any AI." Name, mark, colours, type and rules are in `brand/README.md`.
  2. The three interfaces share one design system: `brand/tokens.css` and `brand/controls.css`.
  3. The commands are `pannier`, `pannier-mcp` and `pannier-desktop`. `tokenless`, `tokenless-mcp` and `tokenless-desktop` stay and do the same, so existing configurations of AI tools keep working.
  4. **Names that programs or stored data depend on stay:** the Python packages `tokenless-*` and modules `tokenless_*`, the entry point group `tokenless.commands`, the folder `~/.tokenless` and the variables `TOKENLESS_*`, the format `tokenless.context-pack` with its generator and schema ID, the native messaging host `com.tokenless.browser_host`, the ID of the extension, the name `tokenless` that the MCP server reports, and the skill `tokenless`.
  5. Reports and earlier decisions keep the name that was right when they were written.
- Alternatives:
  - Rename the technical names too. That needs a migration of data folders, packs, registrations and configurations, and gives the user nothing.
  - "Tiffin", a lunch box with stacked compartments. The name is taken on PyPI by a tool for developers.
- Consequences: Two names exist side by side until a major version changes the technical ones. The text of a pack names Pannier instead of TokenLess, so its token count differs by a few. The typeface Anek Latin (OFL-1.1) is in the wheel of the desktop application, with its license.
- Evidence: `tests/unit/test_brand.py`, `test_ui_colours.py`, `test_packaging.py`.
- Date: 2026-12-28

## ADR-038: The interfaces look like a marked-up document

- Status: Accepted by the owner's request. Changes the look and the line of ADR-037, not the name, the logo or the technical names
- Context: The owner found that the first design of Pannier looked generated: one cut-away corner on every control, yellow and dark green as decoration, slogans of three words, drawings of boxes, and movement on every part of the website.
- Decision:
  1. Yellow only marks words. Spruce is the logo and the main action. The cut-away corner belongs to the logo. The rules are in `brand/README.md`.
  2. The desktop application has a sidebar and lists. The side panel has the same lists, and its three steps are words.
  3. The website opens with one decision and the message that it rests on. The pack follows, with its sources. Whole sentences replace the slogan "Pack once. Clip onto any AI." A first version explained each section in paragraphs; the owner found it too much text. Each section now has a title, one short line and an example. Details and limits are in the documentation.
  4. The Context Playground stays, as that pack: parts can be left out and the next tool chosen. It has no dragging any more, and works without a script. The package `motion` is removed.
- Alternatives:
  - Another typeface and palette. The complaint was about habits and not about these two, and the logo depends on them.
  - Keeping the old playground beside the pack: it said the same thing twice, with 500 lines of script.
- Consequences: The website loads one script, for copying and the phone menu. Functions, routes, stored data and protocols did not change.
- Evidence: `tests/unit/test_ui_colours.py`, `apps/extension/test/browser.ts`, `apps/website/test`.
- Date: 2026-12-29

## Open questions

Question 4 is answered for Phase 1 by ADR-011. A threshold for question 9 is proposed in `TOKEN_BENCHMARKING.md`, section 9.


1. Which operating systems are first-class for the local service?
2. Which browser is the first target?
3. Which AI host is the first integration?
4. Which tokenizer adapters are required for the first release?
5. What is the acceptable local memory footprint?
6. Which OCR engine gives the best quality/resource trade-off?
7. Is desktop packaging needed for the first public MVP?
8. What local authentication mechanism will be used for browser-to-service communication? Proposed in ADR-032: native messaging with one extension ID, tried on macOS.
9. What quality threshold is required before enabling balanced/compact profiles?
10. Does the name Pannier (ADR-037) pass a trademark review, and which domain and repository name will be used?

## Decision template

### ADR-XXX: Title

- Status: Proposed / Accepted / Rejected / Superseded
- Context:
- Decision:
- Alternatives:
- Consequences:
- Date:
