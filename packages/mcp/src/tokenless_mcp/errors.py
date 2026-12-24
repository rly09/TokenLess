"""Failures of the server itself. Failures of the engine are `TokenlessError`."""

from __future__ import annotations

from enum import StrEnum


class ServerErrorCode(StrEnum):
    PATH_NOT_ALLOWED = "PATH_NOT_ALLOWED"
    DOCUMENT_NOT_INGESTED = "DOCUMENT_NOT_INGESTED"
    SERVER_BUSY = "SERVER_BUSY"
    SERVER_STOPPING = "SERVER_STOPPING"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ServerError(Exception):
    """The message is shown to the model, so it says what to do next. It never has content."""

    def __init__(self, code: ServerErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
