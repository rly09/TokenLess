from __future__ import annotations

import re
import time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers import REPO_ROOT, FakeEmbedder
from tokenless_core import RetrievalOptions, ingest
from tokenless_core.chunking import Chunk, Span
from tokenless_core.models import BlockType
from tokenless_core.parsers import PdfiumParser
from tokenless_core.retrieval import (
    Bm25Retriever,
    HybridRetriever,
    Query,
    SemanticRetriever,
    TermIndex,
    analysis,
)
from tokenless_core.retrieval.analysis import query_terms, terms
from tokenless_core.retrieval.stemmer import stem


def chunks_of(*texts: str) -> tuple[Chunk, ...]:
    return tuple(
        Chunk(n, (), (Span(f"b{n}", n + 1, BlockType.PARAGRAPH, 0, len(text), text),))
        for n, text in enumerate(texts)
    )


def bm25(*texts: str, options: RetrievalOptions | None = None) -> Bm25Retriever:
    chunks = chunks_of(*texts)
    return Bm25Retriever(chunks, TermIndex.build(chunks), options)


@pytest.mark.parametrize(
    ("word", "expected"),
    [  # examples from Porter's paper
        ("caresses", "caress"),
        ("ponies", "poni"),
        ("cats", "cat"),
        ("feed", "feed"),
        ("agreed", "agre"),
        ("plastered", "plaster"),
        ("motoring", "motor"),
        ("sing", "sing"),
        ("conflated", "conflat"),
        ("hopping", "hop"),
        ("falling", "fall"),
        ("filing", "file"),
        ("happy", "happi"),
        ("sky", "sky"),
        ("relational", "relat"),
        ("vietnamization", "vietnam"),
        ("hopefulness", "hope"),
        ("electrical", "electr"),
        ("adjustment", "adjust"),
        ("adoption", "adopt"),
        ("probate", "probat"),
        ("controll", "control"),
        ("über", "über"),
        ("co2", "co2"),
    ],
)
def test_porter_stemmer(word: str, expected: str) -> None:
    assert stem(word) == expected


def test_terms_keep_numbers_and_compounds() -> None:
    assert "1234.5" in terms("about 1,234.5 units")
    assert {"input-output", "input", "output"} <= set(terms("input\u2011output"))
    assert "604-32-031" in terms("Part 604\u201332\u2013031")
    assert terms("H_{2}O") == terms("H2O")
    assert "tenant" in terms("tenant\u2019s")


def test_identifiers_are_found_whole_and_by_their_words() -> None:
    text = "Set the max_tokens parameter to limit the length."
    for question in ("max_tokens", "max tokens", "tokens", "MAX_TOKENS"):
        hits = bm25("Nothing here.", text).retrieve(Query.parse(question), 10).hits
        assert [hit.chunk for hit in hits] == [1], question
    assert query_terms("list_of_items") == ["listofitem", "list", "item"]


# The pattern before it was made linear. It must stay as it is: it defines the expected terms.
SLOW_IDENTIFIER = re.compile(r"[^\W_]+(?:_+[^\W_]+)+")


def assert_same_terms_as_before(text: str) -> None:
    now = analysis._identifier_parts(text), terms(text), query_terms(text)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(analysis, "_IDENTIFIER", SLOW_IDENTIFIER)
        before = analysis._identifier_parts(text), terms(text), query_terms(text)
    assert now == before


@pytest.mark.parametrize("folder", ["phase0", "layout"])
def test_terms_of_the_fixtures_are_the_same_as_before(folder: str) -> None:
    paths = sorted((REPO_ROOT / "tests" / "fixtures" / folder).glob("*.pdf"))
    assert paths
    for path in paths:
        for page in ingest(path, parser=PdfiumParser()).pages:
            assert_same_terms_as_before(page.raw_text)


@given(st.text(alphabet="aB1_é²ﬁ\u0301\u00ad-{}^,. \n", max_size=60) | st.text(max_size=60))
def test_terms_of_generated_text_are_the_same_as_before(text: str) -> None:
    assert_same_terms_as_before(text)


@pytest.mark.parametrize("text", ["aa://b:" + "x" * 200_000, "x_" * 100_000, "x" + "_" * 200_000])
def test_a_very_long_word_takes_little_time(text: str) -> None:
    start = time.perf_counter()
    terms(text)
    query_terms(text)
    assert time.perf_counter() - start < 5  # minutes when the time is quadratic


def test_subscripts_are_still_one_word() -> None:
    assert terms("x_1") == terms("x_{1}") == ["x1"]
    assert set(terms("d_{model}")) <= set(terms("d_model"))


def test_questions_lose_function_words_but_not_negations() -> None:
    assert query_terms("What is not the tax?") == ["not", "tax"]
    assert query_terms("Who is it?") == ["who", "is", "it"]  # better than an empty search


def test_rare_words_decide_and_scores_are_ordered() -> None:
    ranking = bm25(
        "The tax is due.", "The tax on a depreciable barn.", "Tax and tax again.", "Nothing."
    ).retrieve(Query.parse("tax on barns"), 10)
    assert ranking.hits[0].chunk == 1
    assert ranking.hits[0].relevance == 1.0
    assert 3 not in [hit.chunk for hit in ranking.hits]
    scores = [hit.score for hit in ranking.hits]
    assert scores == sorted(scores, reverse=True)
    assert ranking.hits[0].components["bm25"] == ranking.hits[0].score


def test_top_k_and_no_match() -> None:
    retriever = bm25(*["tax"] * 9)
    assert len(retriever.retrieve(Query.parse("tax"), 4).hits) == 4
    assert [h.chunk for h in retriever.retrieve(Query.parse("tax"), 4).hits] == [0, 1, 2, 3]
    assert retriever.retrieve(Query.parse("zebra"), 4).hits == ()
    assert bm25().retrieve(Query.parse("tax"), 4).hits == ()


def test_exact_phrases_come_first_and_missing_ones_are_reported() -> None:
    retriever = bm25(
        "straight line, line, straight and line again", "The straight\nline method.", "Other."
    )
    ranking = retriever.retrieve(Query.parse('"straight line method"'), 5)
    assert ranking.hits[0].chunk == 1
    assert ranking.missing_phrases == ()
    ranking = retriever.retrieve(Query.parse("“line of credit” line"), 5)
    assert ranking.missing_phrases == ("line of credit",)
    assert ranking.hits


def test_semantic_relevance_is_measured_from_the_background() -> None:
    chunks = chunks_of("cat", "dog", "tax", "cat and dog")
    embedder = FakeEmbedder()
    retriever = SemanticRetriever(embedder.embed_passages([c.text for c in chunks]), embedder)
    hits = retriever.retrieve(Query.parse("a cat"), 4).hits
    assert [hit.chunk for hit in hits[:2]] == [0, 3]
    assert hits[0].relevance == 1.0
    assert hits[-1].relevance == 0.0
    assert SemanticRetriever([], embedder).retrieve(Query.parse("cat"), 4).hits == ()


def test_hybrid_joins_by_rank_and_keeps_components() -> None:
    chunks = chunks_of("feline animal", "cat", "tax", "dog")
    embedder = FakeEmbedder()
    lexical = Bm25Retriever(chunks, TermIndex.build(chunks))
    semantic = SemanticRetriever(embedder.embed_passages([c.text for c in chunks]), embedder)
    ranking = HybridRetriever(((lexical, 1.0), (semantic, 1.0))).retrieve(Query.parse("cat"), 3)
    assert ranking.hits[0].chunk == 1
    assert ranking.hits[0].score == pytest.approx(2 / 61)
    assert set(ranking.hits[0].components) == {"bm25", "semantic"}
    assert len(ranking.hits) == 3
