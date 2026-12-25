"""Answers the requests of the panel. It checks them, and leaves the work to the package.

Six methods, all of which only read. None takes a path, and none returns more than the panel shows.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tokenless_context import __version__
from tokenless_context.browser import PROTOCOL
from tokenless_context.caution import Caution, cautions
from tokenless_context.codec import MAX_BYTES, MAX_ITEMS, loads, to_dict
from tokenless_context.errors import PackError, PackErrorCode, invalid
from tokenless_context.model import ACTIVE, KINDS, SUPERSEDED, Entry, Evidence, Pack
from tokenless_context.render import EVIDENCE, TITLES, RenderedPack, items_of, render_selected
from tokenless_context.search import TITLE, PackHit, PackIndex
from tokenless_context.store import FILE_NAME, PackStore
from tokenless_core import EstimatedCounter, Status, TokenBudget, TokenlessError

MAX_BUDGET = 1_000_000
MAX_QUESTION = 1000
MAX_MATCHES = 100
MAX_OPENED = 100  # files
MAX_OPENED_BYTES = 100 * 1024 * 1024
_MAX_ID = 2**53 - 1
_FILE = "file:"
_REF = re.compile(r"(?:file:)?[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
_BEFORE, _AROUND = 60, 240  # characters of a match that are shown

Json = dict[str, Any]


class BadRequest(Exception):
    """A request that the panel never sends."""


class Requests:
    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / FILE_NAME
        self._opened_store: PackStore | None = None
        self._opened: dict[str, tuple[Pack, int]] = {}  # files of this connection; never stored
        self._index: tuple[object, PackIndex, list[tuple[str, Pack]], int] | None = None
        self._methods: dict[str, tuple[Callable[..., Json], frozenset[str]]] = {
            "hello": (self._hello, frozenset()),
            "pack.list": (self._list, frozenset()),
            "pack.open": (self._open, frozenset({"text"})),
            "pack.get": (self._get, frozenset({"pack"})),
            "pack.find": (self._find, frozenset({"question"})),
            "pack.render": (
                self._render,
                frozenset({"pack", "revision", "entries", "evidence", "budget", "with_text"}),
            ),
        }

    def answer(self, body: bytes) -> Json:
        """Always an answer. Its errors never repeat content."""
        number = None
        try:
            request = _parsed(body)
            number = request["id"]
            if request["v"] != PROTOCOL:
                return _error(
                    number,
                    "PROTOCOL_MISMATCH",
                    "The extension and TokenLess have different versions. Update both.",
                )
            method, names = self._methods.get(request["method"], (None, None))
            if method is None or request["params"].keys() != names:
                raise BadRequest
            return {"id": number, "result": method(**request["params"])}
        except BadRequest:
            return _error(number, "BAD_REQUEST", "The request has a wrong form.")
        except (PackError, TokenlessError) as error:
            return _error(number, error.code.value, error.message)

    # --- Methods ---

    def _hello(self) -> Json:
        return {"protocol": PROTOCOL, "version": __version__, "max_file_bytes": MAX_BYTES}

    def _list(self) -> Json:
        opened = [_summary(ref, pack) for ref, (pack, _) in self._opened.items()]
        stored = [
            {
                "pack": item.id,
                "title": item.title,
                "revision": item.revision,
                "updated_at": item.updated_at,
                "space": item.space,
            }
            for item in self._store().summaries()
        ]
        return {"packs": [*opened, *stored]}

    def _open(self, text: object) -> Json:
        """A file that the user chose, for as long as the panel is open."""
        if not isinstance(text, str):
            raise BadRequest
        try:
            data = text.encode("utf-8")
        except UnicodeEncodeError:
            raise invalid("A text contains half of a character pair.") from None
        pack = loads(data)
        ref = _FILE + pack.id
        known = self._opened.get(ref)
        if known and to_dict(known[0])["digest"] == to_dict(pack)["digest"]:
            return {"pack": _summary(ref, pack), "outcome": "unchanged"}
        others = [size for name, (_, size) in self._opened.items() if name != ref]
        if len(others) >= MAX_OPENED or sum(others) + len(data) > MAX_OPENED_BYTES:
            raise PackError(
                PackErrorCode.PACK_TOO_LARGE,
                "Too many files are open. Close the panel and open it again.",
            )
        self._opened[ref] = (pack, len(data))
        self._index = None
        return {"pack": _summary(ref, pack), "outcome": "replaced" if known else "added"}

    def _get(self, pack: object) -> Json:
        """Everything that can be chosen, in the order of the finished text."""
        ref = _ref(pack)
        found = self._load(ref)
        shown = _Shown(found)
        groups: dict[str, list[Json]] = {}
        for item in items_of(found, show_ids=False):
            groups.setdefault(item.kind, []).append(shown.item(item.id, required=item.required))
        old = [shown.entry(entry) for entry in found.entries if entry.status == SUPERSEDED]
        return {
            "pack": _summary(ref, found),
            "groups": [{"title": TITLES[kind], "items": items} for kind, items in groups.items()],
            "superseded": old,
        }

    def _find(self, question: object) -> Json:
        if not isinstance(question, str) or len(question) > MAX_QUESTION:
            raise BadRequest
        index, packs, unreadable = self._searchable()
        hits = index.search(question, MAX_MATCHES + 1)
        return {
            "matches": [_match(hit, packs, question) for hit in hits[:MAX_MATCHES]],
            "more": len(hits) > MAX_MATCHES,
            "unreadable": unreadable,
        }

    def _render(
        self,
        pack: object,
        revision: object,
        entries: object,
        evidence: object,
        budget: object,
        with_text: object,
    ) -> Json:
        if type(budget) is not int or not 1 <= budget <= MAX_BUDGET:
            raise BadRequest
        if type(with_text) is not bool or type(revision) is not int:
            raise BadRequest
        chosen, quoted = _names(entries), _names(evidence)
        found = self._load(_ref(pack))
        if found.revision != revision:
            raise PackError(
                PackErrorCode.PACK_CHANGED,
                "The pack was changed in the meantime. Check your selection.",
            )
        limit, counter = TokenBudget(budget), EstimatedCounter()
        result = render_selected(found, counter, limit, chosen, quoted)
        needed = result.budget_needed or limit.needed(result.tokens, result.count_type)
        shown = result.text if with_text else ""
        return {
            "status": result.status.value,
            "text": shown,
            "tokens": result.tokens,
            "budget_needed": needed,
            "tokenizer": result.tokenizer_id,
            "count_type": result.count_type,
            "left_out": sum(item.reason == "budget" for item in result.left_out),
            "cautions": _cautions(found, result),
        }

    # --- Packs ---

    def _store(self) -> PackStore:
        """One for the connection. Opening it changes the file time that `_searchable` uses."""
        if self._opened_store is None:
            self._opened_store = PackStore(self._path)
        return self._opened_store

    def _load(self, ref: str) -> Pack:
        if not ref.startswith(_FILE):
            return self._store().load(ref)
        if ref not in self._opened:
            raise PackError(
                PackErrorCode.PACK_NOT_FOUND, "This file is not open any more. Open it again."
            )
        return self._opened[ref][0]

    def _searchable(self) -> tuple[PackIndex, list[tuple[str, Pack]], int]:
        """Built again only if the file of the packs or the opened files have changed."""
        store = self._store()
        state = self._path.stat()
        key = (state.st_mtime_ns, state.st_size, state.st_ino)
        if self._index is None or self._index[0] != key:
            packs = [(ref, pack) for ref, (pack, _) in self._opened.items()]
            unreadable = 0
            for item in store.summaries():
                try:
                    packs.append((item.id, store.load(item.id)))
                except PackError:  # one damaged pack must not hide the others
                    unreadable += 1
            self._index = (key, PackIndex(pack for _, pack in packs), packs, unreadable)
        return self._index[1:]


# --- Checks ---


def _parsed(body: bytes) -> Json:
    try:
        value = json.loads(body)
    except (ValueError, RecursionError):
        raise BadRequest from None
    if not isinstance(value, dict) or value.keys() != {"v", "id", "method", "params"}:
        raise BadRequest
    if type(value["id"]) is not int or not 1 <= value["id"] <= _MAX_ID:
        raise BadRequest
    if not isinstance(value["method"], str) or not isinstance(value["params"], dict):
        raise BadRequest
    return value


def _ref(value: object) -> str:
    if not isinstance(value, str) or not _REF.fullmatch(value):
        raise BadRequest
    return value


def _names(value: object) -> list[str]:
    if not isinstance(value, list) or len(value) > MAX_ITEMS:
        raise BadRequest
    if not all(isinstance(name, str) and _NAME.fullmatch(name) for name in value):
        raise BadRequest
    return value


def _error(number: int | None, code: str, message: str) -> Json:
    return {"id": number, "error": {"code": code, "message": message}}


# --- What the panel shows ---


def _summary(ref: str, pack: Pack) -> Json:
    return {
        "pack": ref,
        "title": pack.title,
        "revision": pack.revision,
        "updated_at": pack.updated_at,
        "space": None,
    }


class _Shown:
    def __init__(self, pack: Pack) -> None:
        self._entries = {entry.id: entry for entry in pack.entries}
        self._evidence = {item.id: item for item in pack.evidence}
        self._titles = {source.id: source.title for source in pack.sources}

    def item(self, name: str, *, required: bool) -> Json:
        prefix, _, evidence = name.partition(":")
        if evidence:
            return self._quotes(self._evidence[evidence])
        return {**self.entry(self._entries[prefix]), "required": required}

    def entry(self, entry: Entry) -> Json:
        notes = ["Written by an AI, not checked"] if entry.origin.by == "model" else []
        notes += [entry.kind] if entry.kind not in KINDS else []
        notes += [entry.status] if entry.status not in (ACTIVE, SUPERSEDED) else []
        notes += dict.fromkeys(self._place(self._evidence[name]) for name in entry.evidence)
        return {
            "type": "entry",
            "id": entry.id,
            "required": False,
            "style": "code" if entry.kind == "code" else "words",
            "text": entry.text,
            "reason": entry.reason,
            "path": entry.code.path if entry.code else None,
            "notes": notes,
        }

    def _quotes(self, item: Evidence) -> Json:
        return {
            "type": EVIDENCE,
            "id": item.id,
            "required": False,
            "style": "quote",
            "text": "\n\n".join(quote.text for quote in item.quotes),
            "reason": None,
            "path": None,
            "notes": [self._place(item), *item.section[-1:]],
        }

    def _place(self, item: Evidence) -> str:
        pages = ", ".join(map(str, item.pages))
        title = self._titles[item.source]
        return f"{title}, p. {pages}" if pages else title


def _match(hit: PackHit, packs: list[tuple[str, Pack]], question: str) -> Json:
    ref, pack = packs[hit.pack]
    return {
        "pack": ref,
        "pack_title": pack.title,
        "type": hit.kind if hit.kind in (TITLE, EVIDENCE) else "entry",
        "id": hit.id,
        "label": "Pack" if hit.kind == TITLE else TITLES[hit.kind],
        "superseded": hit.status == SUPERSEDED,
        "text": _snippet(hit.text, question),
    }


def _snippet(text: str, question: str) -> str:
    """The place around the first word that was asked for. The rest stays here."""
    text = unicodedata.normalize("NFC", text)
    words = map(re.escape, unicodedata.normalize("NFC", question).split())
    found = re.search("|".join(words), text, re.IGNORECASE)
    start = max(0, found.start() - _BEFORE) if found else 0
    end = start + _AROUND
    return f"{'…' if start else ''}{text[start:end]}{'…' if end < len(text) else ''}"


def _cautions(pack: Pack, result: RenderedPack) -> list[Json]:
    if result.status is Status.BUDGET_INSUFFICIENT:
        return []
    entries = {entry.id for entry in pack.entries}
    evidence = {item.id for item in pack.evidence}

    def kind(caution: Caution) -> str:
        if caution.where in entries:
            return "entry"
        return EVIDENCE if caution.where in evidence else "other"

    return [
        {"type": kind(item), "id": item.where, "detail": item.detail}
        for item in cautions(pack, result.left_out, result.text)
    ]
