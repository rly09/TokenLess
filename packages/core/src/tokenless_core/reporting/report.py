from __future__ import annotations

from dataclasses import asdict, dataclass

from tokenless_core.models import OptimizedDocument
from tokenless_core.serialization import raw_text, to_markdown, to_plain_text
from tokenless_core.tokenizers import TokenCounter

COUNT_TYPE = "local_tokenizer_text_only"


@dataclass(frozen=True, slots=True)
class TokenReport:
    """Counts of text under one tokenizer. Not provider PDF usage and not billing.

    `count_type` says whether they are exact for that tokenizer or an estimate.
    """

    tokenizer_id: str
    original_extracted_text_tokens: int
    normalized_text_tokens: int
    optimized_markdown_tokens: int
    page_marker_tokens: int
    count_type: str = COUNT_TYPE

    @property
    def markdown_reduction_percent(self) -> float:
        """Negative when the Markdown is larger than the extracted text."""
        baseline = self.original_extracted_text_tokens
        return 100 * (baseline - self.optimized_markdown_tokens) / baseline if baseline else 0.0

    def to_dict(self) -> dict[str, object]:
        return {
            **asdict(self),
            "markdown_reduction_percent": round(self.markdown_reduction_percent, 2),
        }


def build_token_report(document: OptimizedDocument, counter: TokenCounter) -> TokenReport:
    markdown = counter.count(to_markdown(document))
    return TokenReport(
        tokenizer_id=counter.tokenizer_id,
        original_extracted_text_tokens=counter.count(raw_text(document.source)),
        normalized_text_tokens=counter.count(to_plain_text(document)),
        optimized_markdown_tokens=markdown,
        page_marker_tokens=markdown - counter.count(to_markdown(document, page_markers=False)),
        count_type=counter.count_type,
    )
