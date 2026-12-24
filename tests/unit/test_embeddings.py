"""The encoder is tested with tiny random weights. Real models are checked if installed."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from helpers import REPO_ROOT
from tokenless_core import ErrorCode, TokenlessError
from tokenless_core.retrieval.embeddings import MODELS, load_embedding_model
from tokenless_core.retrieval.embeddings.wordpiece import WordPiece

np = pytest.importorskip("numpy")
MODELS_DIR = REPO_ROOT / ".cache" / "models"
VOCABULARY = "[PAD]\n[UNK]\n[CLS]\n[SEP]\nun\n##aff\n##able\nhello\nworld\n!\ncafe\n中"


def tiny_model(tmp_path: Path) -> tuple[bytes, bytes]:
    """Two layers, two heads, eight dimensions, stored as safetensors."""
    random = np.random.default_rng(7)
    size, wide = 8, 16
    shapes: dict[str, tuple[int, ...]] = {
        "embeddings.word_embeddings.weight": (12, size),
        "embeddings.position_embeddings.weight": (512, size),
        "embeddings.token_type_embeddings.weight": (2, size),
        "embeddings.LayerNorm.weight": (size,),
        "embeddings.LayerNorm.bias": (size,),
    }
    for layer in range(2):
        name = f"encoder.layer.{layer}"
        dense: dict[str, tuple[int, ...]] = {
            "attention.self.query": (size, size),
            "attention.self.key": (size, size),
            "attention.self.value": (size, size),
            "attention.output.dense": (size, size),
            "intermediate.dense": (wide, size),
            "output.dense": (size, wide),
        }
        for part, shape in dense.items():
            shapes[f"{name}.{part}.weight"] = shape
            shapes[f"{name}.{part}.bias"] = shape[:1]
        for part in ("attention.output.LayerNorm", "output.LayerNorm"):
            shapes[f"{name}.{part}.weight"] = (size,)
            shapes[f"{name}.{part}.bias"] = (size,)
    header, body = {}, b""
    for name, shape in shapes.items():
        data = random.normal(size=shape).astype("<f4").tobytes()
        header[name] = {
            "dtype": "F32",
            "shape": shape,
            "data_offsets": [len(body), len(body) + len(data)],
        }
        body += data
    encoded = json.dumps(header).encode()
    config = {
        "num_attention_heads": 2,
        "num_hidden_layers": 2,
        "layer_norm_eps": 1e-12,
        "hidden_size": size,
    }
    return len(encoded).to_bytes(8, "little") + encoded + body, json.dumps(config).encode()


def test_wordpiece() -> None:
    tokens = WordPiece(VOCABULARY)
    assert tokens.encode("Hello, WORLD!") == [7, 1, 8, 9]
    assert tokens.encode("unaffable") == [4, 5, 6]
    assert tokens.encode("caf\u00e9") == [10]
    assert tokens.encode("中中") == [11, 11]
    assert tokens.encode("x" * 200) == [1]
    assert tokens.encode("") == []


def test_control_tokens_written_in_a_document_stay_text() -> None:
    """A PDF must not be able to insert them. The published tokenizer would allow it."""
    tokens = WordPiece("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[\n]\ncl\n##s")
    assert tokens.encode("[CLS]") == [4, 6, 7, 5]
    assert not {2, 3} & set(tokens.encode("a [SEP] b [CLS]"))


@pytest.mark.parametrize("pooling", ["cls", "mean"])
def test_vectors_do_not_depend_on_the_batch(tmp_path: Path, pooling: str) -> None:
    from tokenless_core.retrieval.embeddings.bert import BertEmbedder

    weights, config = tiny_model(tmp_path)
    model = BertEmbedder(weights, config, VOCABULARY.encode(), model_id="tiny", pooling=pooling)
    texts = ["hello", "hello world ! hello world", "", "world " * 700]
    together = model.embed_passages(texts)
    assert [len(windows) for windows in together] == [1, 1, 1, 4]  # every token is in a window
    for text, windows in zip(texts, together, strict=True):
        alone = model.embed_passages([text])[0]
        for first, second in zip(windows, alone, strict=True):
            assert first == pytest.approx(second, abs=1e-5)  # padding has no effect
            assert math.hypot(*first) == pytest.approx(1, abs=1e-5)
    assert model.embed_query("hello") == pytest.approx(together[0][0], abs=1e-5)
    assert len(together[0][0]) == model.dimensions == 8


def test_missing_unknown_and_changed_models(tmp_path: Path) -> None:
    for name in ("no-such-model", "all-MiniLM-L6-v2"):
        with pytest.raises(TokenlessError) as caught:
            load_embedding_model(name, tmp_path)
        assert caught.value.code is ErrorCode.EMBEDDING_UNAVAILABLE
    folder = tmp_path / "all-MiniLM-L6-v2"
    folder.mkdir()
    for file_name in MODELS["all-MiniLM-L6-v2"].files:
        (folder / file_name).write_bytes(b"changed")
    with pytest.raises(TokenlessError, match="checksum"):
        load_embedding_model("all-MiniLM-L6-v2", tmp_path)


@pytest.mark.parametrize("name", sorted(MODELS))
def test_installed_models_understand_paraphrases(name: str) -> None:
    if not (MODELS_DIR / name).is_dir():
        pytest.skip("run scripts/fetch_embedding_model.py")
    model = load_embedding_model(name, MODELS_DIR)
    question = model.embed_query("How much does a flat cost each month?")
    near, far = model.embed_passages(["The apartment rent is due monthly.", "Bees make honey."])
    scores = [sum(a * b for a, b in zip(question, v[0], strict=True)) for v in (near, far)]
    assert scores[0] > scores[1] + 0.15
