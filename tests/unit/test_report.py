from __future__ import annotations

from helpers import document, line, page
from tokenless_core import build_token_report, optimize, raw_text, to_markdown


class WordCounter:
    tokenizer_id = "test-words"
    count_type = "local_tokenizer_text_only"

    def count(self, text: str) -> int:
        return len(text.split())


def test_report_compares_like_with_like_and_labels_counts() -> None:
    source = document(page(1, [line("some body text")]))
    result = optimize(source)
    report = build_token_report(result, WordCounter())
    assert report.original_extracted_text_tokens == len(raw_text(source).split()) == 3
    assert report.optimized_markdown_tokens == len(to_markdown(result).split()) == 6
    assert report.page_marker_tokens == 3  # "<!--", "p1", "-->"
    assert report.markdown_reduction_percent == -100.0  # growth is reported, not hidden
    assert report.to_dict()["tokenizer_id"] == "test-words"
    assert report.count_type == "local_tokenizer_text_only"


def test_empty_document_does_not_divide_by_zero() -> None:
    report = build_token_report(optimize(document(page(1))), WordCounter())
    assert report.markdown_reduction_percent == 0.0
