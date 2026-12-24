# tokenless-core

A local context engine for AI tools. It reads a PDF, finds the passages for a question, and returns them with page numbers within a token
budget. It can also convert a whole PDF to compact Markdown. No account, no API key, no AI model.

```bash
tokenless setup      # downloads the tokenizer, after showing the source and asking
tokenless doctor     # checks the installation
tokenless ask paper.pdf "What was the sample size?" --budget 2000
tokenless optimize paper.pdf --out paper.md --report paper.json
```

`setup` is the only command that uses the network. The extra `semantic` adds search by meaning.

```python
from pathlib import Path
from tokenless_core import ingest, optimize, to_markdown

if __name__ == "__main__":  # required: the PDF is read in a new process
    print(to_markdown(optimize(ingest(Path("paper.pdf")))))
```

The text of indexed PDFs is stored unencrypted in `~/.tokenless`; `tokenless delete` removes it. Scanned pages are reported, not read.
Public interface: [docs/PYTHON_API.md](https://github.com/rly09/TokenLess/blob/main/docs/PYTHON_API.md).
