"""Context packs for agents, without MCP. An agent sees only the spaces that the user named, adds
revisions, and can neither delete nor replace anything.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from tokenless_context import (
    FILE_NAME,
    Code,
    Origin,
    Pack,
    PackBuilder,
    PackError,
    PackErrorCode,
    PackStore,
    PackSummary,
    add_document_evidence,
    cautions,
    check_space,
    render_pack,
)
from tokenless_core import ErrorCode, Status, TokenBudget, TokenlessError
from tokenless_mcp.service import DocumentService

_EVIDENCE_BUDGET = 2000  # tokens of quoted text for each question


@dataclass(frozen=True, slots=True)
class NewEntry:
    kind: str
    text: str
    reason: str | None = None
    supersedes: tuple[str, ...] = ()
    language: str | None = None
    path: str | None = None


@dataclass(frozen=True, slots=True)
class NewEvidence:
    document_id: str
    question: str


class PackService:
    """Every method blocks and is safe to call from several threads."""

    def __init__(self, documents: DocumentService, spaces: Sequence[str]) -> None:
        self._documents = documents
        self._spaces = tuple(check_space(space) for space in spaces)
        self._store = PackStore(documents.settings.data_dir / FILE_NAME)

    @property
    def spaces(self) -> tuple[str, ...]:
        """New packs go to the first one."""
        return self._spaces

    def packs(self) -> list[PackSummary]:
        return self._store.summaries(self._spaces)

    def create(
        self, title: str, entries: Sequence[NewEntry], evidence: Sequence[NewEvidence]
    ) -> tuple[Pack, list[str]]:
        pack, warnings = self._filled(PackBuilder(title), entries, evidence)
        self._store.create(pack, self._spaces[0])
        return pack, warnings

    def extend(
        self,
        pack_id: str,
        revision: int,
        entries: Sequence[NewEntry],
        evidence: Sequence[NewEvidence],
    ) -> tuple[Pack, list[str]]:
        base = self._store.load(pack_id, self._spaces)
        if base.revision != revision:
            raise PackError(
                PackErrorCode.PACK_CHANGED,
                f"The pack has revision {base.revision} now. Load it again before you add to it.",
            )
        pack, warnings = self._filled(PackBuilder(base=base), entries, evidence)
        self._store.update(pack)
        return pack, warnings

    def load(self, pack_id: str, token_budget: int, question: str | None) -> str:
        """A reply that is within the budget as a whole."""
        pack = self._store.load(pack_id, self._spaces)
        counter = self._documents.counter
        allowance = token_budget
        limit = TokenBudget(token_budget, overhead_tokens=0).available(counter.count_type)
        while True:
            budget = TokenBudget(allowance, overhead_tokens=0)
            result = render_pack(pack, counter, budget, question, show_ids=True)
            head = f"Pack {pack.id}, revision {pack.revision}, status {result.status.value}"
            if result.status is Status.BUDGET_INSUFFICIENT:
                needed = (result.budget_needed or 0) + token_budget - allowance + 50
                if needed > self._documents.settings.max_budget:
                    advice = f"The user can start the server with --max-budget {needed}."
                else:
                    advice = f"Repeat with token_budget={needed}."
                raise TokenlessError(
                    ErrorCode.INVALID_CONFIG,
                    f"The goal, requirements and decisions do not fit, and are never cut. {advice}",
                    stage="selection",
                )
            reply = f"{head}\n\n{result.text}"
            excess = counter.count(reply) - limit
            if excess <= 0:
                return reply
            allowance = max(1, allowance - excess)

    def _filled(
        self, builder: PackBuilder, entries: Sequence[NewEntry], evidence: Sequence[NewEvidence]
    ) -> tuple[Pack, list[str]]:
        """The evidence is quoted by the engine. An agent cannot write a quotation itself.
        Returns the pack and warnings about it."""
        warnings: list[str] = []
        if not entries and not evidence:
            raise PackError(PackErrorCode.PACK_INVALID, "There is nothing to save.")
        for item in evidence:
            record, index, result = self._documents.select(
                item.document_id, item.question, _EVIDENCE_BUDGET
            )
            if result.status is Status.BUDGET_INSUFFICIENT:
                raise PackError(
                    PackErrorCode.EVIDENCE_NOT_FOUND,
                    "The best passage for one of the evidence questions is too long to quote. "
                    "Nothing was saved. Ask for something more specific.",
                )
            if not result.context:
                raise PackError(
                    PackErrorCode.EVIDENCE_NOT_FOUND,
                    "No passage matches one of the evidence questions. Nothing was saved. Try "
                    "other words, or leave that evidence out.",
                )
            warnings += [f"{found.code}: {found.message}" for found in result.warnings]
            add_document_evidence(builder, index, result, record.path.name)
        origin = Origin("model", "mcp")
        for entry in entries:
            code = Code(entry.language, entry.path) if entry.language or entry.path else None
            builder.add_entry(
                entry.kind,
                entry.text,
                origin,
                reason=entry.reason,
                code=code,
                supersedes=entry.supersedes,
            )
        pack = builder.build()
        return pack, [*dict.fromkeys(warnings), *(str(caution) for caution in cautions(pack))]
