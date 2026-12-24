"""Failures of the application. The engine has its own (`TokenlessError`)."""

from __future__ import annotations

from enum import StrEnum


class AppErrorCode(StrEnum):
    NOT_FOUND = "NOT_FOUND"
    INVALID_REQUEST = "INVALID_REQUEST"
    NAME_TAKEN = "NAME_TAKEN"
    NOT_READY = "NOT_READY"
    PAGE_UNAVAILABLE = "PAGE_UNAVAILABLE"
    ALREADY_RUNNING = "ALREADY_RUNNING"
    STORAGE_FAILED = "STORAGE_FAILED"
    ANSWER_FAILED = "ANSWER_FAILED"


class AppError(Exception):
    """An expected failure. The message is shown to the user and has no document content."""

    def __init__(self, code: AppErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def not_found(what: str) -> AppError:
    return AppError(AppErrorCode.NOT_FOUND, f"This {what} no longer exists.")


def invalid(message: str) -> AppError:
    return AppError(AppErrorCode.INVALID_REQUEST, message)
