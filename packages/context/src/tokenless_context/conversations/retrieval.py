"""Search in imported conversations. The engine ranks; the store only hands it the terms."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from tokenless_context.conversations.model import Message
from tokenless_context.conversations.store import ConversationStore, ConversationSummary, Filter
from tokenless_context.ranking import Ranker, searchable, text_chunk
from tokenless_core.integration import Bm25Retriever, Chunk, Query, TermIndex, query_terms, terms

_EXCERPT_SOURCE = 200_000  # of a very long message, only this much is searched for an excerpt
_PASSAGE = re.compile(r"\S(?:.{0,298}\S)?(?!\S)|\S{300}", re.DOTALL)


@dataclass(frozen=True, slots=True)
class MessageHit:
    conversation: ConversationSummary
    message: Message
    excerpt: str  # "…" marks what was cut

    @property
    def reference(self) -> str:
        """As the commands take it."""
        return f"{self.conversation.id[:8]}:{self.message.number}"


@dataclass(frozen=True, slots=True)
class Found:
    titles: tuple[ConversationSummary, ...] = ()  # conversations whose title matches
    messages: tuple[MessageHit, ...] = ()  # best first
    missing_phrases: tuple[str, ...] = ()  # text in quotation marks that is nowhere


def search(
    store: ConversationStore, question: str, where: Filter | None = None, limit: int = 10
) -> Found:
    """Best first, as the engine ranks them. It compares whole English words, so messages that
    contain every word of the question letter by letter follow, as in `PackIndex`. A message with
    the exact text in quotation marks comes before all others."""
    where = where or Filter()
    words = _key(re.sub('["“”]', " ", question)).split()
    if not words or limit < 1:
        return Found()
    query = Query.parse(searchable(question))
    keys, index = store.statistics(query_terms(query.text), where)
    chunks = _candidates(store, query, keys, index)
    ranking = Bm25Retriever(chunks, index).retrieve(query, limit)
    chosen = [keys[hit.chunk] for hit in ranking.hits]
    if len(chosen) < limit:
        shown = set(chosen)
        for key, _, message in store.messages([key for key in keys if key not in shown]):
            text = _key(message.search_text)
            if all(word in text for word in words):
                chosen.append(key)
                if len(chosen) == limit:
                    break
    summaries = {item.id: item for item in store.summaries(where.platform)}
    hits = [
        MessageHit(summaries[name], message, _excerpt(message.search_text, question, words))
        for _, name, message in store.messages(chosen)
        if name in summaries
    ]
    fitting = store.having(where)
    titles = [item for item in summaries.values() if item.id in fitting]
    best = Ranker([item.title for item in titles]).best(question, limit)
    return Found(tuple(titles[n] for n in best), tuple(hits), ranking.missing_phrases)


def _candidates(
    store: ConversationStore, query: Query, keys: Sequence[int], index: TermIndex
) -> list[Chunk]:
    """The engine reads texts only to look for phrases. Messages that lack a word of every phrase
    need not be read. Words with other signs are not used for this, because they have several
    forms."""
    wanted: set[int] = set()
    for phrase in query.phrases:
        required = [t for t in terms(phrase) if t.isalpha() and t in index.postings]
        if not required or "_" in phrase:
            wanted.update(range(len(keys)))
            break
        wanted.update(set.intersection(*(set(index.postings[term]) for term in required)))
    numbers = {keys[number]: number for number in sorted(wanted)}
    return [
        text_chunk(numbers[key], searchable(message.search_text))
        for key, _, message in store.messages(list(numbers))
    ]


def _excerpt(text: str, question: str, words: Sequence[str]) -> str:
    passages = list(_PASSAGE.finditer(text, 0, _EXCERPT_SOURCE))
    if not passages:
        return ""
    best = Ranker([passage[0] for passage in passages]).best(question, 1)
    if not best:
        best = [n for n, passage in enumerate(passages) if words[0] in _key(passage[0])] or [0]
    found = passages[best[0]]
    before = "… " if text[: found.start()].strip() else ""
    after = " …" if text[found.end() :].strip() else ""
    return f"{before}{found[0]}{after}"


def _key(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()
