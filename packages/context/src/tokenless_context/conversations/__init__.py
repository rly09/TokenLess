"""Conversations from official exports of AI websites: import, search, and reuse in a pack.

The user exports and imports by hand. Nothing here opens a website (docs/CONVERSATIONS.md).
"""

from tokenless_context.conversations.exports import Refused, read_export
from tokenless_context.conversations.model import PLATFORMS, ROLES, Conversation, Message, Part
from tokenless_context.conversations.packs import add_messages
from tokenless_context.conversations.retrieval import Found, MessageHit, search
from tokenless_context.conversations.store import (
    FILE_NAME,
    ConversationStore,
    ConversationSummary,
    Filter,
    ImportReport,
)

__all__ = [
    "FILE_NAME",
    "PLATFORMS",
    "ROLES",
    "Conversation",
    "ConversationStore",
    "ConversationSummary",
    "Filter",
    "Found",
    "ImportReport",
    "Message",
    "MessageHit",
    "Part",
    "Refused",
    "add_messages",
    "read_export",
    "search",
]
