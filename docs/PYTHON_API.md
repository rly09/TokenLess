# Python API

The public interface of `tokenless-core` 0.1. It runs on this computer: no network, no API key, no AI model.

```bash
pip install tokenless-core
```

Not on PyPI yet. Until then, build the package from the repository (`README.md`, "Install").

## 1. What is public

| Module | For |
|---|---|
| `tokenless_core` | Applications: convert a PDF, ask it questions, count tokens |
| `tokenless_core.integration` | Integrations that rank or render on their own, or bring their own parser, model or worker process |

Every other module is internal, even without an underscore. The MCP server and the desktop application use only these two, and a test
checks it. Another test fails when a public name is added, removed or left out of this page.

### Rules for changes

- Versions are `0.MINOR.PATCH` for now. A PATCH release never breaks code that uses the public names.
- A name or parameter is removed or changed only in a MINOR release. Where possible it works for one more MINOR release first, with a
  `DeprecationWarning` that names the replacement.
- New names, new optional parameters, new fields in results and new `ErrorCode` values can come in any release. Handle codes that you do
  not know.
- The text of the output can change in any release that says so: PDF extraction improves. `optimizer_version` and `parser` name what
  made a result. The index is rebuilt by itself when they change.
- Error codes are stable. Error messages are for people and are not.

## 2. Convert a PDF

```python
from pathlib import Path

from tokenless_core import ingest, optimize, to_markdown

if __name__ == "__main__":
    document = ingest(Path("paper.pdf"))
    result = optimize(document)
    print(to_markdown(result))
    print("Pages without text:", document.pages_requiring_ocr)
```

**The line `if __name__ == "__main__":` is required** in a program that you start as a file. The PDF is read in a new process, which
imports that file again.

## 3. Ask a PDF

```python
from pathlib import Path

from tokenless_core import (
    ContextEngine,
    EstimatedCounter,
    IndexStore,
    Status,
    TokenBudget,
    default_data_dir,
)

if __name__ == "__main__":
    engine = ContextEngine(IndexStore(default_data_dir() / "index.sqlite3"))
    index = engine.index(Path("paper.pdf"))  # read once, then taken from the index
    result = engine.build_context(
        index, "What was the sample size?", EstimatedCounter(), TokenBudget(2000)
    )
    if result.status is Status.NO_MATCH:
        print("Not found in the text")
    else:
        print(result.pages)  # where the evidence is
        print(result.prompt)  # passages with page marks and the question
```

`EstimatedCounter` is an approximation, and its results say so. For exact counts of OpenAI models, run `tokenless setup` once and use
`TiktokenCounter("gpt-5", default_data_dir() / "tokenizers")`.

Search by meaning needs the extra `semantic` and a model that `tokenless setup` installs:

```python
from tokenless_core import ContextEngine, IndexStore, default_data_dir, load_embedding_model

home = default_data_dir()
engine = ContextEngine(
    IndexStore(home / "index.sqlite3"),
    embedder=lambda: load_embedding_model("bge-small-en-v1.5", home / "models"),
)
# then: engine.build_context(index, question, counter, budget, "hybrid")
```

## 4. Names in `tokenless_core`

| Name | |
|---|---|
| `ingest`, `optimize` | Read a PDF; clean it up with a record of every change |
| `to_markdown`, `to_plain_text`, `raw_text` | Output with page marks; without them; the text as extracted |
| `Document`, `OptimizedDocument` | Their results. Read them; do not build them yourself |
| `ContextEngine`, `ContextResult`, `ContextWarning` | Index a PDF, select context, read the result |
| `Status` | `OK`, `PARTIAL`, `NO_MATCH`, `BUDGET_INSUFFICIENT` |
| `IndexStore`, `DocumentIndex` | The local index. It holds the text of the PDFs, unencrypted |
| `TokenBudget` | Tokens for the whole prompt, with a margin for estimates |
| `TokenCounter`, `TiktokenCounter`, `EstimatedCounter` | The interface for counting, and its two implementations |
| `TokenReport`, `build_token_report` | Counts before and after `optimize` |
| `load_embedding_model` | An installed and verified local model |
| `EngineConfig`, `Limits`, `FurnitureOptions`, `ChunkingOptions`, `RetrievalOptions`, `SelectionOptions`, `load_config` | Settings, also from a TOML file |
| `default_data_dir` | The folder shared by all TokenLess programs: `TOKENLESS_HOME` or `~/.tokenless` |
| `TokenlessError`, `ErrorCode` | Every expected failure. Messages never contain document text |
| `__version__` | |

## 5. Names in `tokenless_core.integration`

| Name | |
|---|---|
| `Parser`, `IsolatedParser`, `SourceFile`, `read_source` | The interface of a PDF parser, the default one, and its checked input |
| `EmbeddingProvider`, `Vector`, `ModelSpec`, `MODELS` | The interface of an embedding model, and the reviewed models |
| `Query`, `Hit`, `Ranking`, `Retriever` | A question and its ranked passages |
| `TermIndex`, `Bm25Retriever`, `SemanticRetriever`, `HybridRetriever` | The three search methods |
| `Chunk`, `Span`, `BlockType` | A passage and its parts, each with its page |
| `Selection`, `Omission`, `select_context` | Choose passages for a budget, and name what was left out |
| `Rendered`, `SourceRef`, `render_context`, `render_prompt` | Text with page marks, and its sources |
| `index_key` | Changes when an index must be rebuilt |
| `terms`, `query_terms`, `sentence_starts` | How the engine divides text into words and sentences |
| `confined`, `limit_this_process` | Limits for a worker process that opens untrusted files (ADR-013) |
| `log_event` | Logging that refuses document content |

## 6. Command line

| Command | |
|---|---|
| `tokenless setup` | Shows source, license, size and SHA-256 of each download, asks, downloads and verifies. `--yes` agrees without asking, `--dry-run` only shows |
| `tokenless doctor` | Checks the installation without network. Exit code 1 if something is broken. `--json` |
| `tokenless optimize FILE --out FILE.md --report FILE.json` | A whole PDF as Markdown, with token counts and every change. Never overwrites a PDF; replaces another file only with `--force` |
| `tokenless index`, `ask`, `delete` | Index, question, deletion (`CONTEXT_ENGINE.md`) |
| `tokenless pack` | Context packs (`CONTEXT_PACKS.md`), if `tokenless-context` is installed |

Another package can add a command with an entry point in the group `tokenless.commands`. The function gets the remaining arguments and returns the exit code. It cannot
replace a command of the engine.

The report contains the text that was removed or inserted. Treat it like the PDF.

Exit codes: 0 success, 1 error or declined, 2 wrong options, 3 nothing found, 4 budget too small.
