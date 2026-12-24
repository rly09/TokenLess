"""Routes. Each one checks its input, calls one service and shapes the reply."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from tokenless_core import ErrorCode, TokenlessError
from tokenless_core.integration import log_event, query_terms
from tokenless_desktop.application import Application
from tokenless_desktop.errors import AppError, AppErrorCode, invalid
from tokenless_desktop.services.search import excerpt
from tokenless_desktop.storage import Conversation, Document, Turn

UI = Path(__file__).resolve().parent.parent / "ui"
_MAX_JSON = 4 * 1024 * 1024
_MAX_SPANS = 500
_THEMES = ("system", "light", "dark")
_STATUS = {
    AppErrorCode.NOT_FOUND: 404,
    AppErrorCode.INVALID_REQUEST: 400,
    AppErrorCode.NAME_TAKEN: 409,
    AppErrorCode.NOT_READY: 409,
    AppErrorCode.ALREADY_RUNNING: 409,
    AppErrorCode.PAGE_UNAVAILABLE: 422,
    AppErrorCode.STORAGE_FAILED: 500,
    AppErrorCode.ANSWER_FAILED: 500,
}

Body = Mapping[str, Any]


def create_app(application: Application) -> Starlette:
    api = _Api(application)
    routes = [
        Route("/api/state", api.get(api.state)),
        Route("/api/documents", api.upload, methods=["POST"]),
        Route("/api/documents/{id}", api.post(api.rename_document), methods=["PATCH"]),
        Route("/api/documents/{id}", api.post(api.delete_document), methods=["DELETE"]),
        Route("/api/documents/{id}/retry", api.post(api.retry_document), methods=["POST"]),
        Route("/api/documents/{id}/layout", api.get(api.layout)),
        Route("/api/documents/{id}/pages/{page:int}/image", api.image),
        Route("/api/documents/{id}/pages/{page:int}/text", api.get(api.page_text)),
        Route(
            "/api/documents/{id}/pages/{page:int}/find",
            api.post(api.find_on_page),
            methods=["POST"],
        ),
        Route("/api/documents/{id}/find", api.post(api.find), methods=["POST"]),
        Route("/api/documents/{id}/marks", api.post(api.marks), methods=["POST"]),
        Route("/api/collections", api.post(api.add_collection), methods=["POST"]),
        Route("/api/collections/{id}", api.post(api.rename_collection), methods=["PATCH"]),
        Route("/api/collections/{id}", api.post(api.delete_collection), methods=["DELETE"]),
        Route("/api/collections/{id}/members", api.post(api.set_member), methods=["POST"]),
        Route("/api/search", api.post(api.search), methods=["POST"]),
        Route("/api/conversations", api.get(api.conversations)),
        Route("/api/conversations/{id}", api.get(api.conversation)),
        Route("/api/conversations/{id}", api.post(api.delete_conversation), methods=["DELETE"]),
        Route("/api/questions", api.post(api.ask), methods=["POST"]),
        Route("/api/questions/{id}/prompt", api.get(api.prompt)),
        Route("/api/preferences", api.post(api.set_preferences), methods=["PATCH"]),
        Route("/api/privacy", api.get(api.privacy)),
        Route("/api/privacy/delete-everything", api.post(api.delete_everything), methods=["POST"]),
        Mount("/", StaticFiles(directory=UI, html=True)),
    ]
    handlers: dict[Any, Any] = {
        AppError: _app_error,
        TokenlessError: _engine_error,
        Exception: _unexpected,
    }
    return Starlette(routes=routes, exception_handlers=handlers)


class _Api:
    def __init__(self, application: Application) -> None:
        self._app = application

    # Wrappers: services block, so they run in threads.

    def get(self, work: Callable[[Mapping[str, Any]], object]) -> Callable[[Request], Any]:
        async def endpoint(request: Request) -> Response:
            return JSONResponse(await run_in_threadpool(work, request.path_params))

        return endpoint

    def post(self, work: Callable[[Mapping[str, Any], Body], object]) -> Callable[[Request], Any]:
        async def endpoint(request: Request) -> Response:
            body = await _json(request)
            return JSONResponse(await run_in_threadpool(work, request.path_params, body))

        return endpoint

    # Library

    def state(self, _: Mapping[str, Any]) -> object:
        library = self._app.library
        return {
            "documents": [self._document(item) for item in library.documents()],
            "collections": [asdict(item) for item in library.collections()],
            "preferences": {"theme": "system", **library.store.preferences()},
            "semantic_problem": library.semantic_problem(),
            "models_folder": str(self._app.settings.models_dir),
            "home_folder": str(self._app.settings.home),
            "model": self._app.workspace.model_id,
        }

    async def upload(self, request: Request) -> Response:
        """The body is the file. Its name is in a header, not in the address."""
        library = self._app.library
        limit = self._app.settings.engine.limits.max_file_bytes
        name = unquote(request.headers.get("x-file-name", ""))
        collection = request.headers.get("x-collection") or None
        incoming = library.incoming_file()
        size = 0
        try:
            with incoming.open("wb") as handle:
                async for part in request.stream():
                    size += len(part)
                    if size > limit:
                        raise TokenlessError(
                            ErrorCode.FILE_TOO_LARGE,
                            f"The file is larger than the limit of {limit // 1024**2} MB.",
                            stage="validation",
                        )
                    await run_in_threadpool(handle.write, part)
        except BaseException:
            incoming.unlink(missing_ok=True)
            raise
        document, new = await run_in_threadpool(library.add, incoming, name, collection)
        return JSONResponse({"document": self._document(document), "new": new}, 201 if new else 200)

    def rename_document(self, path: Mapping[str, Any], body: Body) -> object:
        self._app.library.rename(path["id"], _text(body, "name"))
        return {}

    def delete_document(self, path: Mapping[str, Any], _: Body) -> object:
        self._app.delete_document(path["id"])
        return {}

    def retry_document(self, path: Mapping[str, Any], _: Body) -> object:
        self._app.library.retry(path["id"])
        return {}

    def add_collection(self, _: Mapping[str, Any], body: Body) -> object:
        return {"id": self._app.library.add_collection(_text(body, "name"))}

    def rename_collection(self, path: Mapping[str, Any], body: Body) -> object:
        self._app.library.rename_collection(path["id"], _text(body, "name"))
        return {}

    def delete_collection(self, path: Mapping[str, Any], _: Body) -> object:
        self._app.library.delete_collection(path["id"])
        return {}

    def set_member(self, path: Mapping[str, Any], body: Body) -> object:
        member = body.get("member")
        if not isinstance(member, bool):
            raise _malformed()
        self._app.library.set_member(path["id"], _text(body, "document_id"), member=member)
        return {}

    # Reader

    def layout(self, path: Mapping[str, Any]) -> object:
        return {"pages": self._app.reader.layout(path["id"])}

    async def image(self, request: Request) -> Response:
        try:
            width = int(request.query_params.get("width", "1000"))
        except ValueError:
            raise _malformed() from None
        path = request.path_params
        picture = await run_in_threadpool(self._app.reader.picture, path["id"], path["page"], width)
        return Response(picture, media_type="image/png")

    def page_text(self, path: Mapping[str, Any]) -> object:
        lines = self._app.reader.lines(path["id"], path["page"])
        return {"lines": [[text, *rect] for text, rect in lines]}

    def find(self, path: Mapping[str, Any], body: Body) -> object:
        return {"pages": self._app.reader.find(path["id"], _text(body, "text"))}

    def find_on_page(self, path: Mapping[str, Any], body: Body) -> object:
        return {
            "matches": self._app.reader.find_on_page(path["id"], path["page"], _text(body, "text"))
        }

    def marks(self, path: Mapping[str, Any], body: Body) -> object:
        marks, complete = self._app.reader.marks(path["id"], _spans(body))
        return {"pages": {str(page): rects for page, rects in marks.items()}, "complete": complete}

    # Search and questions

    def search(self, _: Mapping[str, Any], body: Body) -> object:
        result = self._app.search.search(
            _text(body, "query"), _ids(body), _text(body, "method", "auto")
        )
        return asdict(result)

    def conversations(self, _: Mapping[str, Any]) -> object:
        return {"conversations": [_conversation(c) for c in self._app.workspace.conversations()]}

    def conversation(self, path: Mapping[str, Any]) -> object:
        return {"turns": [_turn(turn) for turn in self._app.workspace.turns(path["id"])]}

    def delete_conversation(self, path: Mapping[str, Any], _: Body) -> object:
        self._app.workspace.delete(path["id"])
        return {}

    def ask(self, _: Mapping[str, Any], body: Body) -> object:
        conversation = _text(body, "conversation_id", "") or None
        found, turn = self._app.workspace.ask(_text(body, "question"), _ids(body), conversation)
        return {"conversation_id": found, "turn": _turn(turn)}

    def prompt(self, path: Mapping[str, Any]) -> object:
        return {"prompt": self._app.workspace.prompt(path["id"])}

    # Settings and privacy

    def set_preferences(self, _: Mapping[str, Any], body: Body) -> object:
        theme = _text(body, "theme")
        if theme not in _THEMES:
            raise _malformed()
        self._app.library.store.set_preference("theme", theme)
        return {}

    def privacy(self, _: Mapping[str, Any]) -> object:
        return {
            "folder": str(self._app.settings.data_dir),
            "bytes": self._app.library.storage_bytes(),
        }

    def delete_everything(self, _: Mapping[str, Any], body: Body) -> object:
        if body.get("confirm") is not True:
            raise _malformed()
        return {"deleted": self._app.delete_everything()}

    def _document(self, document: Document) -> dict[str, object]:
        activity = self._app.library.activity(document.id)
        shown = asdict(document)
        for name in ("content_hash", "index_key"):  # internal
            del shown[name]
        return {**shown, "activity": asdict(activity) if activity else None}


def _conversation(conversation: Conversation) -> dict[str, object]:
    return asdict(conversation)


def _turn(turn: Turn) -> dict[str, object]:
    words = frozenset(query_terms(turn.question))
    evidence = [
        {**asdict(item), "pages": item.pages, "excerpt": excerpt(item.text, words)}
        for item in turn.evidence
    ]
    return {**asdict(turn), "evidence": evidence}


async def _json(request: Request) -> Body:
    data = b""
    async for part in request.stream():
        data += part
        if len(data) > _MAX_JSON:
            raise _malformed()
    try:
        body = json.loads(data or b"{}")
    except ValueError:
        raise _malformed() from None
    if not isinstance(body, dict):
        raise _malformed()
    return body


def _text(body: Body, name: str, default: str | None = None) -> str:
    value = body.get(name, default)
    if not isinstance(value, str):
        raise _malformed()
    return value


def _ids(body: Body) -> list[str] | None:
    value = body.get("document_ids")
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise _malformed()
    return value


def _spans(body: Body) -> list[tuple[int, str]]:
    value = body.get("spans")
    if not isinstance(value, list) or len(value) > _MAX_SPANS:
        raise _malformed()
    for item in value:
        if not (
            isinstance(item, list)
            and len(item) == 2
            and type(item[0]) is int
            and isinstance(item[1], str)
        ):
            raise _malformed()
    return [(page, text) for page, text in value]


def _malformed() -> AppError:
    return invalid("The request is not valid.")


async def _app_error(_: Request, error: AppError) -> Response:
    return _error(error.code.value, error.message, _STATUS[error.code])


async def _engine_error(_: Request, error: TokenlessError) -> Response:
    return _error(error.code.value, error.message, 422)


async def _unexpected(_: Request, error: Exception) -> Response:
    log_event("request_failed", code=type(error).__name__)
    return _error("UNEXPECTED", "Something went wrong. Your documents were not changed.", 500)


def _error(code: str, message: str, status: int) -> Response:
    return JSONResponse({"error": {"code": code, "message": message}}, status)
