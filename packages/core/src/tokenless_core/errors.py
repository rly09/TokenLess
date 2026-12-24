"""Structured errors with stable codes (docs/CORE_ENGINE.md, section 7)."""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    PDF_ENCRYPTED = "PDF_ENCRYPTED"
    PDF_CORRUPT = "PDF_CORRUPT"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    PAGE_LIMIT_EXCEEDED = "PAGE_LIMIT_EXCEEDED"
    TIME_LIMIT_EXCEEDED = "TIME_LIMIT_EXCEEDED"
    MEMORY_LIMIT_EXCEEDED = "MEMORY_LIMIT_EXCEEDED"
    TEXT_LIMIT_EXCEEDED = "TEXT_LIMIT_EXCEEDED"
    WORKER_START_FAILED = "WORKER_START_FAILED"
    WORKER_CRASHED = "WORKER_CRASHED"
    WORKER_INVALID_RESPONSE = "WORKER_INVALID_RESPONSE"
    TOKENIZER_UNAVAILABLE = "TOKENIZER_UNAVAILABLE"
    EMBEDDING_UNAVAILABLE = "EMBEDDING_UNAVAILABLE"
    INDEX_UNAVAILABLE = "INDEX_UNAVAILABLE"
    INVALID_CONFIG = "INVALID_CONFIG"
    DOWNLOAD_FAILED = "DOWNLOAD_FAILED"
    OUTPUT_REFUSED = "OUTPUT_REFUSED"


class TokenlessError(Exception):
    """An expected failure. Messages must never contain document content."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        stage: str,
        retryable: bool = False,
        page: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.stage = stage
        self.retryable = retryable
        self.page = page

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code.value,
            "message": self.message,
            "stage": self.stage,
            "retryable": self.retryable,
            "page": self.page,
        }
