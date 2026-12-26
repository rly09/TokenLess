"""Failures of packs and conversations. Failures of the engine are `TokenlessError`."""

from __future__ import annotations

from enum import StrEnum


class PackErrorCode(StrEnum):
    PACK_NOT_FOUND = "PACK_NOT_FOUND"
    PACK_EXISTS = "PACK_EXISTS"
    PACK_CHANGED = "PACK_CHANGED"
    PACK_INVALID = "PACK_INVALID"
    PACK_DAMAGED = "PACK_DAMAGED"
    PACK_TOO_LARGE = "PACK_TOO_LARGE"
    PACK_VERSION_UNSUPPORTED = "PACK_VERSION_UNSUPPORTED"
    FILE_EXISTS = "FILE_EXISTS"
    FILE_UNREADABLE = "FILE_UNREADABLE"
    STORE_UNAVAILABLE = "STORE_UNAVAILABLE"
    EVIDENCE_NOT_FOUND = "EVIDENCE_NOT_FOUND"
    BROWSER_UNAVAILABLE = "BROWSER_UNAVAILABLE"
    CONVERSATION_NOT_FOUND = "CONVERSATION_NOT_FOUND"
    EXPORT_UNSUPPORTED = "EXPORT_UNSUPPORTED"
    EXPORT_DAMAGED = "EXPORT_DAMAGED"
    EXPORT_TOO_LARGE = "EXPORT_TOO_LARGE"


class PackError(Exception):
    """An expected failure. The message names places in a file, never its content."""

    def __init__(self, code: PackErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def invalid(message: str) -> PackError:
    return PackError(PackErrorCode.PACK_INVALID, message)
