from __future__ import annotations

import os
import socket
from pathlib import Path

import pytest

from helpers import TOKENIZER_DIR
from tokenless_core import ErrorCode, TokenlessError
from tokenless_core.tokenizers import TiktokenCounter
from tokenless_core.tokenizers.tiktoken_adapter import VOCABULARIES

VOCABULARY = VOCABULARIES["o200k_base"]
needs_vocabulary = pytest.mark.skipif(
    not (TOKENIZER_DIR / VOCABULARY.cache_name).is_file(),
    reason="run scripts/fetch_tokenizer.py to enable tokenizer tests",
)


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


@needs_vocabulary
@pytest.mark.usefixtures("no_network")
def test_counts_offline_with_a_named_tokenizer() -> None:
    before = os.environ.get("TIKTOKEN_CACHE_DIR")
    counter = TiktokenCounter("gpt-5", TOKENIZER_DIR)
    assert counter.count("") == 0
    assert counter.count("hello world") == 2
    assert "o200k_base" in counter.tokenizer_id
    assert "gpt-5" in counter.tokenizer_id
    assert os.environ.get("TIKTOKEN_CACHE_DIR") == before


@needs_vocabulary
def test_control_tokens_in_documents_are_plain_text() -> None:
    assert TiktokenCounter("gpt-5", TOKENIZER_DIR).count("<|endoftext|>") > 1


@pytest.mark.usefixtures("no_network")
@pytest.mark.parametrize("content", [None, b"tampered"])
def test_missing_or_tampered_vocabulary_is_an_error(tmp_path: Path, content: bytes | None) -> None:
    if content is not None:
        (tmp_path / VOCABULARY.cache_name).write_bytes(content)
    with pytest.raises(TokenlessError) as caught:
        TiktokenCounter("gpt-5", tmp_path)
    assert caught.value.code is ErrorCode.TOKENIZER_UNAVAILABLE


@pytest.mark.parametrize("model", ["claude-opus-5-6", "gemini-3-pro", "gpt-4"])
def test_unsupported_models_never_get_a_substitute(model: str) -> None:
    with pytest.raises(TokenlessError) as caught:
        TiktokenCounter(model, TOKENIZER_DIR)
    assert caught.value.code is ErrorCode.TOKENIZER_UNAVAILABLE
