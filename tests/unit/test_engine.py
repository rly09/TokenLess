"""The complete path: PDF, index, question, context."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import sys
from pathlib import Path

import pytest

from helpers import FIXTURES, TOKENIZER_DIR, FakeEmbedder, pdf_with_text
from tokenless_core import (
    ContextEngine,
    EngineConfig,
    ErrorCode,
    IndexStore,
    Limits,
    Status,
    TokenBudget,
    TokenlessError,
)
from tokenless_core.cli import main
from tokenless_core.intake import SourceFile
from tokenless_core.models import Document
from tokenless_core.parsers import PdfiumParser
from tokenless_core.tokenizers import EstimatedCounter

COUNTER = EstimatedCounter()
PAGES = ("The cat sleeps all day.", "The tax is due in April.", "A dog barks at night.")


class CountingParser(PdfiumParser):
    calls = 0

    def parse(self, source: SourceFile, limits: Limits) -> Document:
        self.calls += 1
        return super().parse(source, limits)


@pytest.fixture
def parser() -> CountingParser:
    return CountingParser()


@pytest.fixture
def engine(tmp_path: Path, parser: CountingParser) -> ContextEngine:
    return ContextEngine(IndexStore(tmp_path / "i.sqlite3"), parser=parser, embedder=FakeEmbedder)


def test_a_file_is_parsed_once_until_it_changes(
    tmp_path: Path, engine: ContextEngine, parser: CountingParser
) -> None:
    path = pdf_with_text(tmp_path / "a.pdf", *PAGES)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    first = engine.index(path)
    again = ContextEngine(IndexStore(tmp_path / "i.sqlite3"), parser=parser)
    assert again.index(path) == first
    assert parser.calls == 1
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before

    pdf_with_text(path, "The tax is due in May.")
    second = engine.index(path)
    assert parser.calls == 2
    assert second.key != first.key
    answer = engine.build_context(second, "When is the tax due?", COUNTER, TokenBudget(1000))
    assert "May" in answer.context
    assert "April" not in answer.context
    assert engine.delete(path) == 1


@pytest.mark.parametrize("method", ["bm25", "semantic", "hybrid"])
def test_each_method_finds_the_page(tmp_path: Path, method: str, engine: ContextEngine) -> None:
    index = engine.index(pdf_with_text(tmp_path / "a.pdf", *PAGES))
    result = engine.build_context(index, "Is the tax due?", COUNTER, TokenBudget(1000), method)
    assert result.status is Status.OK
    assert "[p. 2]" in result.context
    assert 2 in result.pages
    assert result.context in result.prompt
    assert result.count_type != "local_tokenizer_text_only"  # an estimate says so
    data = json.loads(json.dumps(result.to_dict()))
    assert data["tokens"]["document"] == result.document_tokens > 0


def test_errors_are_structured(tmp_path: Path) -> None:
    engine = ContextEngine(IndexStore(tmp_path / "i.sqlite3"), parser=PdfiumParser())
    index = engine.index(pdf_with_text(tmp_path / "a.pdf", *PAGES))
    budget = TokenBudget(1000)
    for question, method, code in (
        ("  ", "bm25", ErrorCode.INVALID_CONFIG),
        ("tax", "magic", ErrorCode.INVALID_CONFIG),
        ("tax", "hybrid", ErrorCode.EMBEDDING_UNAVAILABLE),
    ):
        with pytest.raises(TokenlessError) as caught:
            engine.build_context(index, question, COUNTER, budget, method)
        assert caught.value.code is code


def test_unsearched_pages_and_missing_phrases_are_reported(tmp_path: Path) -> None:
    engine = ContextEngine(IndexStore(tmp_path / "i.sqlite3"))
    index = engine.index(FIXTURES / "mixed_scanned.pdf")
    result = engine.build_context(index, 'the "purple walrus" report', COUNTER, TokenBudget(4000))
    found = {warning.code: warning.pages for warning in result.warnings}
    assert found["OCR_REQUIRED"] == (2,)
    assert "PHRASE_NOT_FOUND" in found


def test_logs_have_no_content(
    tmp_path: Path, engine: ContextEngine, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    index = engine.index(pdf_with_text(tmp_path / "private-name.pdf", *PAGES))
    engine.build_context(index, "Is the tax due?", COUNTER, TokenBudget(1000))
    assert caplog.records
    assert "tax" not in caplog.text
    assert "private-name" not in caplog.text


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = pdf_with_text(tmp_path / "a.pdf", *PAGES)
    shared = [str(path), "--data-dir", str(tmp_path / "data")]
    assert main(["index", *shared]) == 0
    assert "3 pages" in capsys.readouterr().out
    assert main(["ask", *shared, "When is the tax due?", "--estimate"]) == 0
    output = capsys.readouterr().out
    assert "[p. 2]" in output
    assert "estimate/" in output
    assert main(["ask", *shared, "When is the tax due?", "--estimate", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    assert main(["ask", *shared, "zebra", "--estimate"]) == 3
    assert main(["ask", *shared, "tax", "--estimate", "--budget", "20"]) == 4
    capsys.readouterr()
    assert main(["ask", *shared, "tax"]) == 1  # no vocabulary: never a silent substitute
    assert "TOKENIZER_UNAVAILABLE" in capsys.readouterr().err
    assert main(["delete", *shared]) == 0
    assert "1 index" in capsys.readouterr().out


def test_output_does_not_depend_on_the_code_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = pdf_with_text(tmp_path / "a.pdf", "The café opens at nine.")
    raw = io.BytesIO()
    # Like a pipe on Windows, where the code page lacks characters of the document.
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="ascii"))
    shared = [str(path), "--data-dir", str(tmp_path / "data")]
    assert main(["ask", *shared, "When does it open?", "--estimate", "--json"]) == 0
    sys.stdout.flush()
    assert "café" in raw.getvalue().decode("utf-8")


def test_query_settings_do_not_touch_the_index(tmp_path: Path, parser: CountingParser) -> None:
    from tokenless_core import RetrievalOptions

    path = pdf_with_text(tmp_path / "a.pdf", *PAGES)
    store = IndexStore(tmp_path / "i.sqlite3")
    ContextEngine(store, parser=parser).index(path)
    changed = EngineConfig(retrieval=RetrievalOptions(top_k=1))
    engine = ContextEngine(store, changed, parser)
    assert len(engine.rank(engine.index(path), "cat dog tax").hits) == 1
    assert parser.calls == 1


@pytest.mark.skipif(not TOKENIZER_DIR.is_dir(), reason="needs the tokenizer")
def test_reduction_compares_the_same_tokenizer(tmp_path: Path, engine: ContextEngine) -> None:
    from tokenless_core.tokenizers import TiktokenCounter

    counter = TiktokenCounter("gpt-5", TOKENIZER_DIR)
    index = engine.index(pdf_with_text(tmp_path / "a.pdf", *PAGES))
    result = engine.build_context(index, "tax", counter, TokenBudget(1000))
    assert result.document_tokens == counter.count(index.raw_text)
    assert result.context_tokens == counter.count(result.context)
    assert result.prompt_tokens == counter.count(result.prompt)
