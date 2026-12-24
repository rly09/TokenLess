"""The public interface: its names are fixed, documented, and all that the adapters use."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

import tokenless_core
from helpers import REPO_ROOT
from tokenless_core import integration

GUIDE = REPO_ROOT / "docs" / "PYTHON_API.md"
PUBLIC_MODULES = {"tokenless_core", "tokenless_core.integration"}

# To add a name, add it here and to docs/PYTHON_API.md. To remove or rename one, follow the rules
# for changes in that document first.
APPLICATION_NAMES = """
    ChunkingOptions ContextEngine ContextResult ContextWarning Document DocumentIndex EngineConfig
    ErrorCode EstimatedCounter FurnitureOptions IndexStore Limits OptimizedDocument
    RetrievalOptions SelectionOptions Status TiktokenCounter TokenBudget TokenCounter TokenReport
    TokenlessError __version__ build_token_report default_data_dir ingest load_config
    load_embedding_model optimize raw_text to_markdown to_plain_text
"""
INTEGRATION_NAMES = """
    MODELS Bm25Retriever BlockType Chunk EmbeddingProvider Hit HybridRetriever IsolatedParser
    ModelSpec Omission Parser Query Ranking Rendered Retriever Selection SemanticRetriever
    SourceFile SourceRef Span TermIndex Vector confined index_key limit_this_process log_event
    query_terms read_source render_context render_prompt select_context sentence_starts terms
"""


def test_the_public_names_are_the_agreed_ones() -> None:
    assert set(tokenless_core.__all__) == set(APPLICATION_NAMES.split())
    assert set(integration.__all__) == set(INTEGRATION_NAMES.split())
    for module in (tokenless_core, integration):
        assert all(hasattr(module, name) for name in module.__all__)


def test_every_public_name_is_documented() -> None:
    documented = set(re.findall(r"`(\w+)", GUIDE.read_text(encoding="utf-8")))
    assert {*tokenless_core.__all__, *integration.__all__} - documented == set()


def _engine_imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            found.add(node.module or "")
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
    return {name for name in found if name.split(".")[0] in ("tokenless_core", "tokenless_setup")}


@pytest.mark.parametrize("package", ["context", "mcp", "desktop"])
def test_adapters_use_only_the_public_interface(package: str) -> None:
    files = list((REPO_ROOT / "packages" / package).rglob("*.py"))
    assert files
    for path in files:
        assert _engine_imports(path) <= PUBLIC_MODULES, path


def test_the_downloads_are_loaded_by_the_setup_command_only() -> None:
    core = REPO_ROOT / "packages" / "core" / "src" / "tokenless_core"
    users = [
        path.name for path in core.rglob("*.py") if "tokenless_setup" in path.read_text("utf-8")
    ]
    assert users == ["cli.py"]
    code = (
        "import sys, tokenless_core, tokenless_core.integration, tokenless_core.cli\n"
        "print(sorted(name for name in sys.modules if name.startswith('tokenless_setup')))"
    )
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "[]"


def test_examples_in_the_guide_are_valid_python() -> None:
    examples = re.findall(r"```python\n(.*?)```", GUIDE.read_text(encoding="utf-8"), re.DOTALL)
    assert examples
    for example in examples:
        compile(example, "PYTHON_API.md", "exec")
        for node in ast.walk(ast.parse(example)):
            if isinstance(node, ast.ImportFrom) and node.module in PUBLIC_MODULES:
                module = sys.modules[node.module]
                assert {alias.name for alias in node.names} <= set(module.__all__)
