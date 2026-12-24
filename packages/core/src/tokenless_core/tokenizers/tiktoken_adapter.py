"""OpenAI tokenizer adapter that cannot reach the network.

`tiktoken` downloads a vocabulary on first use and caches it in a temporary directory.
That would break the offline guarantee, so this adapter requires a vocabulary that was
fetched explicitly (`tokenless setup`) and verifies it before loading.
"""

from __future__ import annotations

import hashlib
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from typing import NamedTuple

import tiktoken

from tokenless_core.errors import ErrorCode, TokenlessError
from tokenless_core.tokenizers.base import EXACT


class Vocabulary(NamedTuple):
    url: str
    sha256: str
    size_bytes: int

    @property
    def cache_name(self) -> str:
        # tiktoken's own cache naming scheme; not used for security.
        return hashlib.sha1(self.url.encode(), usedforsecurity=False).hexdigest()


VOCABULARIES = {
    "o200k_base": Vocabulary(
        "https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken",
        "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d",
        3_613_922,
    ),
    "cl100k_base": Vocabulary(
        "https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken",
        "223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7",
        1_681_126,
    ),
}
_CACHE_VARIABLE = "TIKTOKEN_CACHE_DIR"
_ENVIRONMENT_LOCK = threading.Lock()


class TiktokenCounter:
    count_type = EXACT

    def __init__(self, model: str, vocabulary_dir: Path) -> None:
        try:
            encoding_name = tiktoken.encoding_name_for_model(model)
        except KeyError as error:
            raise _unavailable("tiktoken has no tokenizer mapping for this model.") from error
        vocabulary = VOCABULARIES.get(encoding_name)
        if vocabulary is None:
            raise _unavailable(f"Encoding {encoding_name} is not supported yet.")
        _verify(encoding_name, vocabulary, vocabulary_dir)
        with _cache_directory(vocabulary_dir):
            self._encoding = tiktoken.get_encoding(encoding_name)
        self._id = f"tiktoken-{version('tiktoken')}/{encoding_name} (model {model})"

    @property
    def tokenizer_id(self) -> str:
        return self._id

    def count(self, text: str) -> int:
        # encode_ordinary: text such as "<|endoftext|>" in a PDF is data, not a control token.
        return len(self._encoding.encode_ordinary(text))


def _verify(name: str, vocabulary: Vocabulary, directory: Path) -> None:
    path = directory / vocabulary.cache_name
    install = f"tokenless setup --tokenizer {name} --embedding-model none"
    if not path.is_file():
        raise _unavailable(f"Vocabulary not installed. Install it with: {install}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != vocabulary.sha256:
        raise _unavailable(f"Vocabulary checksum mismatch. Install it again with: {install}")


@contextmanager
def _cache_directory(directory: Path) -> Iterator[None]:
    """tiktoken takes its cache location only from the environment; restore it afterwards."""
    with _ENVIRONMENT_LOCK:
        previous = os.environ.get(_CACHE_VARIABLE)
        os.environ[_CACHE_VARIABLE] = str(directory)
        try:
            yield
        finally:
            if previous is None:
                del os.environ[_CACHE_VARIABLE]
            else:
                os.environ[_CACHE_VARIABLE] = previous


def _unavailable(message: str) -> TokenlessError:
    return TokenlessError(ErrorCode.TOKENIZER_UNAVAILABLE, message, stage="tokenization")
