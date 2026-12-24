"""Packs as JSON: strict reading of untrusted files, and a digest that other languages can repeat.

The digest is SHA-256 over the canonical JSON (RFC 8785) of the pack without its `digest`. The
format has no fractions, so sorting the names and leaving out spaces is all that the canonical
form needs. It finds damage and careless edits. It does not prove who wrote a pack.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from typing import Any, NoReturn, TypeVar

from tokenless_context.errors import PackError, PackErrorCode, invalid
from tokenless_context.model import (
    ACTIVE,
    AUTHORS,
    FORMAT,
    Code,
    Entry,
    Evidence,
    Origin,
    Pack,
    Quote,
    Source,
)

MAX_BYTES = 20 * 1024 * 1024
MAX_ITEMS = 5000  # of entries, evidence or sources
MAX_TEXT = 1_000_000
MAX_NAME = 300
MAX_DEPTH = 32
_MAX_INTEGER = 2**53 - 1  # larger ones are not exact in JavaScript

_T = TypeVar("_T")
_PACK_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_WORD = re.compile(r"[a-z][a-z0-9_]{0,63}")
_VERSION = re.compile(r"(\d{1,4})\.(\d{1,4})")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_COMMIT = re.compile(r"[0-9a-f]{7,64}")
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
_DRIVE = re.compile(r"[A-Za-z]:")


def canonical(value: object) -> bytes:
    text = json.dumps(_sorted(value), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    try:
        return text.encode("utf-8")
    except UnicodeEncodeError:
        raise invalid("A text contains half of a character pair.") from None


def _sorted(value: object) -> object:
    """Names in the order of their UTF-16 units, as RFC 8785 and JavaScript have it."""
    if isinstance(value, Mapping):
        names = sorted(value, key=lambda name: str(name).encode("utf-16-be"))
        return {name: _sorted(value[name]) for name in names}
    if isinstance(value, (list, tuple)):
        return [_sorted(item) for item in value]
    return value


def digest(data: Mapping[str, object]) -> str:
    content = {name: value for name, value in data.items() if name != "digest"}
    return hashlib.sha256(canonical(content)).hexdigest()


# --- Writing ---


def to_dict(pack: Pack) -> dict[str, object]:
    data = {
        **pack.extra,
        "format": FORMAT,
        "version": pack.version,
        "manifest": _present(
            pack.manifest_extra,
            id=pack.id,
            revision=pack.revision,
            title=pack.title,
            created_at=pack.created_at,
            updated_at=pack.updated_at,
            generator=pack.generator,
            copied_from=pack.copied_from,
        ),
        "entries": [_entry_dict(entry) for entry in pack.entries],
        "evidence": [_evidence_dict(item) for item in pack.evidence],
        "sources": [
            _present(
                source.extra,
                id=source.id,
                type=source.type,
                title=source.title,
                sha256=source.sha256,
                pages=source.pages,
                platform=source.platform,
                parser=source.parser,
            )
            for source in pack.sources
        ],
    }
    return {**data, "digest": {"algorithm": "sha256", "value": digest(data)}}


def dumps(pack: Pack) -> str:
    return json.dumps(to_dict(pack), ensure_ascii=False, indent=2) + "\n"


def _entry_dict(entry: Entry) -> dict[str, object]:
    code = entry.code
    return _present(
        entry.extra,
        id=entry.id,
        kind=entry.kind,
        status=entry.status,
        text=entry.text,
        reason=entry.reason,
        code=None
        if code is None
        else _present(code.extra, language=code.language, path=code.path, commit=code.commit),
        origin=_present(
            entry.origin.extra,
            by=entry.origin.by,
            via=entry.origin.via,
            platform=entry.origin.platform,
            model=entry.origin.model,
        ),
        evidence=list(entry.evidence) or None,
        supersedes=list(entry.supersedes) or None,
    )


def _evidence_dict(item: Evidence) -> dict[str, object]:
    return _present(
        item.extra,
        id=item.id,
        source=item.source,
        section=list(item.section) or None,
        quotes=[_present(q.extra, page=q.page, block=q.block, text=q.text) for q in item.quotes],
    )


def _present(extra: Mapping[str, object], /, **values: object) -> dict[str, object]:
    return {**extra, **{name: value for name, value in values.items() if value is not None}}


# --- Reading ---


def checked(pack: Pack) -> Pack:
    """The pack, after every check that a file gets."""
    data = to_dict(pack)
    if len(canonical(data)) > MAX_BYTES:
        raise _too_large()
    return from_dict(data)


def loads(data: bytes) -> Pack:
    """Read an untrusted file. Every problem is a `PackError`, and its message has no content."""
    if len(data) > MAX_BYTES:
        raise _too_large()
    try:
        value = json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=_unique,
            parse_float=_no_fraction,
            parse_constant=_no_fraction,
            parse_int=_integer,
        )
    except UnicodeDecodeError:
        raise invalid("The file is not UTF-8 text.") from None
    except RecursionError:
        raise invalid("The file is nested too deeply.") from None
    except json.JSONDecodeError as error:
        raise invalid(f"The file is not JSON (line {error.lineno}).") from None
    _check_values(value)
    if not isinstance(value, dict):
        raise invalid("The file is not a context pack.")
    return from_dict(value)


def from_dict(data: Mapping[str, Any]) -> Pack:
    top = _Fields(data, "pack")
    if data.get("format") != FORMAT:
        raise invalid("The file is not a context pack.")
    top.word("format", re.compile(re.escape(FORMAT)))
    version = top.word("version", _VERSION)
    if version.split(".")[0] != "1":
        raise PackError(
            PackErrorCode.PACK_VERSION_UNSUPPORTED,
            "This pack has a newer format than this version of TokenLess can read. Update it.",
        )
    seal = top.child("digest")
    expected = seal.word("value", _SHA256)
    if seal.word("algorithm", _WORD) != "sha256":
        raise invalid("pack.digest.algorithm must be sha256.")
    if digest(data) != expected:
        raise PackError(
            PackErrorCode.PACK_DAMAGED,
            "The content does not match its digest. The pack was damaged, or changed by hand.",
        )
    manifest = top.child("manifest")
    pack = Pack(
        id=manifest.word("id", _PACK_ID),
        revision=manifest.number("revision"),
        title=manifest.name("title"),
        created_at=manifest.time("created_at"),
        updated_at=manifest.time("updated_at"),
        generator=manifest.name("generator"),
        copied_from=manifest.optional("copied_from", lambda n: manifest.word(n, _PACK_ID)),
        manifest_extra=manifest.rest(),
        version=version,
        entries=top.items("entries", _entry),
        evidence=top.items("evidence", _evidence),
        sources=top.items("sources", _source),
        extra=top.rest(),
    )
    _check_links(pack)
    return pack


class _Fields:
    """Takes the known fields of an object, with checks. The rest belongs to a later version."""

    def __init__(self, data: object, where: str) -> None:
        if not isinstance(data, Mapping):
            raise invalid(f"{where} must be an object.")
        self._left = dict(data)
        self._where = where

    def _take(self, name: str) -> Any:  # noqa: ANN401 - checked by the caller
        if name not in self._left:
            self._fail(name, "is missing")
        return self._left.pop(name)

    def _fail(self, name: str, problem: str) -> NoReturn:
        raise invalid(f"{self._where}.{name} {problem}.")

    def optional(self, name: str, read: Callable[[str], _T]) -> _T | None:
        return read(name) if name in self._left else None

    def text(self, name: str) -> str:
        value = self._take(name)
        if not isinstance(value, str) or not value.strip():
            self._fail(name, "must be a text that is not empty")
        if len(value) > MAX_TEXT:
            self._fail(name, f"is longer than {MAX_TEXT} characters")
        if "\0" in value:
            self._fail(name, "contains a zero character")
        return str(value)

    def name(self, name: str) -> str:
        value = self.text(name)
        if len(value) > MAX_NAME or _CONTROL.search(value):
            self._fail(name, f"must be one line of at most {MAX_NAME} characters")
        return value

    def word(self, name: str, pattern: re.Pattern[str]) -> str:
        value = self._take(name)
        if not isinstance(value, str) or not pattern.fullmatch(value):
            self._fail(name, "has a wrong form")
        return str(value)

    def number(self, name: str) -> int:
        value = self._take(name)
        if type(value) is not int or not 1 <= value <= _MAX_INTEGER:
            self._fail(name, "must be a whole number from 1")
        return int(value)

    def time(self, name: str) -> str:
        value = self.word(name, _TIME)
        try:
            datetime.fromisoformat(value)
        except ValueError:
            self._fail(name, "is not a date and time")
        return value

    def path(self, name: str) -> str:
        value = self.name(name)
        parts = value.replace("\\", "/").split("/")
        if parts[0] in ("", "~") or ".." in parts or _DRIVE.match(value):
            self._fail(name, "must be a relative path without '..'")
        return value

    def child(self, name: str) -> _Fields:
        return _Fields(self._take(name), f"{self._where}.{name}")

    def items(self, name: str, read: Callable[[_Fields], _T]) -> tuple[_T, ...]:
        where = f"{self._where}.{name}"
        return tuple(read(_Fields(v, f"{where}[{n}]")) for n, v in enumerate(self._list(name)))

    def names(self, name: str, pattern: re.Pattern[str] | None = None) -> tuple[str, ...]:
        """An optional list of texts."""
        if name not in self._left:
            return ()
        values = self._list(name)
        holder = _Fields({str(n): v for n, v in enumerate(values)}, f"{self._where}.{name}")
        keys = [str(n) for n in range(len(values))]
        return tuple(holder.word(k, pattern) if pattern else holder.name(k) for k in keys)

    def _list(self, name: str) -> list[object]:
        value = self._take(name)
        if not isinstance(value, list):
            self._fail(name, "must be a list")
        if len(value) > MAX_ITEMS:
            self._fail(name, f"has more than {MAX_ITEMS} items")
        return list(value)

    def rest(self) -> dict[str, object]:
        return self._left


def _entry(fields: _Fields) -> Entry:
    """An unknown kind or status belongs to a later version. It is kept, and shown as a note."""
    origin = fields.child("origin")
    code = fields.child("code") if "code" in fields.rest() else None
    return Entry(
        id=fields.word("id", _ID),
        kind=fields.word("kind", _WORD),
        text=fields.text("text"),
        status=fields.optional("status", lambda n: fields.word(n, _WORD)) or ACTIVE,
        reason=fields.optional("reason", fields.text),
        origin=Origin(
            by=origin.word("by", re.compile("|".join(AUTHORS))),
            via=origin.word("via", _WORD),
            platform=origin.optional("platform", origin.name),
            model=origin.optional("model", origin.name),
            extra=origin.rest(),
        ),
        code=None
        if code is None
        else Code(
            language=code.optional("language", code.name),
            path=code.optional("path", code.path),
            commit=code.optional("commit", lambda n: code.word(n, _COMMIT)),
            extra=code.rest(),
        ),
        evidence=fields.names("evidence", _ID),
        supersedes=fields.names("supersedes", _ID),
        extra=fields.rest(),
    )


def _evidence(fields: _Fields) -> Evidence:
    found = Evidence(
        id=fields.word("id", _ID),
        source=fields.word("source", _ID),
        section=fields.names("section"),
        quotes=fields.items("quotes", _quote),
        extra=fields.rest(),
    )
    if not found.quotes:
        raise invalid("Evidence needs at least one quote.")
    return found


def _quote(fields: _Fields) -> Quote:
    return Quote(
        text=fields.text("text"),
        page=fields.optional("page", fields.number),
        block=fields.optional("block", lambda n: fields.word(n, _ID)),
        extra=fields.rest(),
    )


def _source(fields: _Fields) -> Source:
    return Source(
        id=fields.word("id", _ID),
        type=fields.word("type", _WORD),
        title=fields.name("title"),
        sha256=fields.optional("sha256", lambda n: fields.word(n, _SHA256)),
        pages=fields.optional("pages", fields.number),
        platform=fields.optional("platform", fields.name),
        parser=fields.optional("parser", fields.name),
        extra=fields.rest(),
    )


def _check_links(pack: Pack) -> None:
    entries = _unique_ids("entries", (entry.id for entry in pack.entries))
    evidence = _unique_ids("evidence", (item.id for item in pack.evidence))
    _unique_ids("sources", (source.id for source in pack.sources))
    sources = {source.id: source for source in pack.sources}
    for entry in pack.entries:
        if not evidence.issuperset(entry.evidence):
            raise invalid("An entry refers to evidence that is not in the pack.")
        if not entries.issuperset(entry.supersedes) or entry.id in entry.supersedes:
            raise invalid("An entry supersedes itself, or one that is not in the pack.")
    for item in pack.evidence:
        if item.source not in sources:
            raise invalid("Evidence refers to a source that is not in the pack.")
        last = sources[item.source].pages
        if last is not None and any(page > last for page in item.pages):
            raise invalid("Evidence names a page that its source does not have.")


def _unique_ids(name: str, values: Iterable[str]) -> set[str]:
    found: set[str] = set()
    for value in values:
        if value in found:
            raise invalid(f"pack.{name} has the same ID twice.")
        found.add(value)
    return found


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Programs differ in which of two equal names they use, so neither is accepted."""
    found = dict(pairs)
    if len(found) != len(pairs):
        raise invalid("The file has the same name twice in one object.")
    return found


def _no_fraction(_: str) -> NoReturn:
    raise invalid("The file contains a number with a fraction. The format has none.")


def _integer(text: str) -> int:
    if len(text) > 17 or abs(int(text)) > _MAX_INTEGER or text == "-0":
        raise invalid("The file contains a number that not every program can read exactly.")
    return int(text)


def _check_values(value: object) -> None:
    """Depth and characters, also in fields that this version does not know."""
    waiting = [(value, 1)]
    while waiting:
        item, depth = waiting.pop()
        if depth > MAX_DEPTH:
            raise invalid("The file is nested too deeply.")
        if isinstance(item, dict):
            waiting.extend((part, depth + 1) for part in (*item.keys(), *item.values()))
        elif isinstance(item, list):
            waiting.extend((part, depth + 1) for part in item)
        elif isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeEncodeError:
                raise invalid("A text contains half of a character pair.") from None


def _too_large() -> PackError:
    return PackError(
        PackErrorCode.PACK_TOO_LARGE, f"A pack can have at most {MAX_BYTES // 1024**2} MiB."
    )
