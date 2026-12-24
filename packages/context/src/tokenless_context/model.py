"""The context pack: what is known about a task, who wrote it, and where it comes from.

Entries are statements by a person or a model. Evidence is quoted from a source, word for word.
The two are kept apart, so that a model's summary is never mistaken for a quotation.
`extra` holds fields of later 1.x versions, which are kept and passed on.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime

from tokenless_context.errors import invalid

FORMAT = "tokenless.context-pack"
VERSION = "1.0"

GOAL = "goal"
REQUIREMENT = "requirement"
DECISION = "decision"
OPEN_QUESTION = "open_question"
NEXT_STEP = "next_step"
CODE = "code"
FACT = "fact"
NOTE = "note"
KINDS = (GOAL, REQUIREMENT, DECISION, OPEN_QUESTION, NEXT_STEP, CODE, FACT, NOTE)

ACTIVE = "active"
DONE = "done"
SUPERSEDED = "superseded"
STATUSES = (ACTIVE, DONE, SUPERSEDED)

AUTHORS = ("user", "model")
SOURCE_TYPES = ("document", "conversation", "file", "web", "other")

Extra = Mapping[str, object]
_NUMBERED = re.compile(r"[a-z](\d{1,9})")


@dataclass(frozen=True, slots=True)
class Origin:
    by: str  # one of AUTHORS
    via: str  # how it came here, such as "command_line", "handoff_form" or "mcp"
    platform: str | None = None
    model: str | None = None
    extra: Extra = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Code:
    language: str | None = None
    path: str | None = None  # relative, for orientation only; it is never opened
    commit: str | None = None
    extra: Extra = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Entry:
    id: str
    kind: str
    text: str
    origin: Origin
    status: str = ACTIVE
    reason: str | None = None
    code: Code | None = None
    evidence: tuple[str, ...] = ()
    supersedes: tuple[str, ...] = ()
    extra: Extra = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Quote:
    text: str
    page: int | None = None  # counted from 1, as in the engine
    block: str | None = None
    extra: Extra = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    source: str
    quotes: tuple[Quote, ...]
    section: tuple[str, ...] = ()
    extra: Extra = field(default_factory=dict)

    @property
    def pages(self) -> tuple[int, ...]:
        return tuple(sorted({quote.page for quote in self.quotes if quote.page is not None}))


@dataclass(frozen=True, slots=True)
class Source:
    id: str
    type: str
    title: str  # a file name without its folder
    sha256: str | None = None
    pages: int | None = None
    platform: str | None = None
    parser: str | None = None
    extra: Extra = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Pack:
    id: str
    revision: int
    title: str
    created_at: str
    updated_at: str
    generator: str
    entries: tuple[Entry, ...] = ()
    evidence: tuple[Evidence, ...] = ()
    sources: tuple[Source, ...] = ()
    copied_from: str | None = None
    version: str = VERSION
    extra: Extra = field(default_factory=dict)
    manifest_extra: Extra = field(default_factory=dict)


def timestamp(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def copy_of(pack: Pack) -> Pack:
    """The same content under a new identity."""
    return replace(pack, id=str(uuid.uuid4()), revision=1, copied_from=pack.id)


class PackBuilder:
    """Creates a pack, or the next revision of one. Nothing is removed: entries are superseded."""

    def __init__(self, title: str = "", *, base: Pack | None = None) -> None:
        self._base = base
        self._title = base.title if base else title
        self._entries = list(base.entries) if base else []
        self._evidence = list(base.evidence) if base else []
        self._sources = list(base.sources) if base else []

    def add_source(
        self,
        type_: str,
        title: str,
        *,
        sha256: str | None = None,
        pages: int | None = None,
        platform: str | None = None,
        parser: str | None = None,
    ) -> str:
        """Returns the ID. A source that is already there is not added twice."""
        for known in self._sources:
            if sha256 and known.sha256 == sha256 and known.parser == parser:
                return known.id
        identifier = _next_id("s", [source.id for source in self._sources])
        self._sources.append(
            Source(identifier, type_, title, sha256, pages, platform, parser),
        )
        return identifier

    def add_evidence(
        self, source: str, quotes: Sequence[Quote], section: Sequence[str] = ()
    ) -> str:
        for known in self._evidence:
            if known.source == source and known.quotes == tuple(quotes):
                return known.id
        identifier = _next_id("v", [item.id for item in self._evidence])
        self._evidence.append(Evidence(identifier, source, tuple(quotes), tuple(section)))
        return identifier

    def add_entry(
        self,
        kind: str,
        text: str,
        origin: Origin,
        *,
        reason: str | None = None,
        code: Code | None = None,
        evidence: Sequence[str] = (),
        supersedes: Sequence[str] = (),
    ) -> str:
        if kind not in KINDS:
            raise invalid(f"The kind of an entry must be one of {', '.join(KINDS)}.")
        for old in supersedes:
            self.set_status(old, SUPERSEDED)
        identifier = _next_id("e", [entry.id for entry in self._entries])
        self._entries.append(
            Entry(
                identifier,
                kind,
                text,
                origin,
                reason=reason,
                code=code,
                evidence=tuple(evidence),
                supersedes=tuple(supersedes),
            )
        )
        return identifier

    def set_status(self, entry_id: str, status: str) -> None:
        for number, entry in enumerate(self._entries):
            if entry.id == entry_id:
                self._entries[number] = replace(entry, status=status)
                return
        raise invalid("There is no entry with this ID in the pack.")

    def build(self, now: datetime | None = None) -> Pack:
        """Checked in the same way as a pack from a file."""
        from tokenless_context import __version__
        from tokenless_context.codec import checked

        moment = timestamp(now)
        generator = f"tokenless-context {__version__}"
        content = (tuple(self._entries), tuple(self._evidence), tuple(self._sources))
        if self._base is None:
            identifier = str(uuid.uuid4())
            pack = Pack(identifier, 1, self._title, moment, moment, generator, *content)
        else:
            entries, evidence, sources = content
            pack = replace(
                self._base,
                revision=self._base.revision + 1,
                updated_at=moment,
                generator=generator,
                entries=entries,
                evidence=evidence,
                sources=sources,
            )
        return checked(pack)


def _next_id(prefix: str, used: Sequence[str]) -> str:
    numbers = [
        int(m[1]) for name in used if name[:1] == prefix and (m := _NUMBERED.fullmatch(name))
    ]
    return f"{prefix}{max(numbers, default=0) + 1}"
