"""The desktop application with real PDFs, processes, files and HTTP, but without a window."""

from __future__ import annotations

import http.client
import json
import logging
import shutil
import signal
import sqlite3
import struct
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest

from helpers import FIXTURES, LOCKED_PDF, FakeEmbedder, pdf_with_text
from tokenless_core import ErrorCode, Limits, TokenlessError
from tokenless_core.retrieval.embeddings import EmbeddingProvider, Vector
from tokenless_desktop.application import Application, build
from tokenless_desktop.cli import main
from tokenless_desktop.errors import AppError, AppErrorCode
from tokenless_desktop.rendering import PageRenderer
from tokenless_desktop.services.answers import AnswerProvider
from tokenless_desktop.settings import AppSettings
from tokenless_desktop.storage import Document, DocumentState
from tokenless_desktop.web.api import create_app
from tokenless_desktop.web.server import LocalServer

INTRO = "This page introduces the household."
CATS = "The cat sleeps on the warm windowsill every afternoon."
TAXES = "The tax return must be filed before the end of April."


def _no_model() -> EmbeddingProvider:
    raise TokenlessError(ErrorCode.EMBEDDING_UNAVAILABLE, "Not installed.", stage="embedding")


Start = Callable[..., Application]


@pytest.fixture
def start(tmp_path: Path) -> Iterator[Start]:
    running: list[Application] = []

    def run(
        load: Callable[[], EmbeddingProvider] = FakeEmbedder,
        provider: AnswerProvider | None = None,
    ) -> Application:
        application = build(
            AppSettings(home=tmp_path / "home"), load_embedder=load, answer_provider=provider
        )
        running.append(application)
        return application

    yield run
    for application in running:
        application.close()


def wait(ready: Callable[[], object], seconds: float = 30) -> None:
    deadline = time.monotonic() + seconds
    while not ready():
        assert time.monotonic() < deadline, "timeout"
        time.sleep(0.02)


def add(app: Application, source: Path, name: str = "", *, semantic: bool = True) -> Document:
    incoming = app.library.incoming_file()
    shutil.copy(source, incoming)
    document, _ = app.library.add(incoming, name or source.name)

    def finished() -> bool:
        now = app.library.document(document.id)
        done = now.semantic if semantic else now.state is DocumentState.READY
        return done or now.state is DocumentState.FAILED

    wait(finished)
    return app.library.document(document.id)


def two_documents(app: Application, folder: Path) -> tuple[Document, Document]:
    return (
        add(app, pdf_with_text(folder / "cats.pdf", INTRO, CATS)),
        add(app, pdf_with_text(folder / "taxes.pdf", TAXES)),
    )


# Library


def test_import_keeps_the_original_and_the_metadata(start: Start, tmp_path: Path) -> None:
    app = start()
    original = pdf_with_text(tmp_path / "cats.pdf", INTRO, CATS)
    before = original.read_bytes()
    document = add(app, original, "../../My\ncats.pdf")
    assert document.name == "../../My cats.pdf"  # only shown, never used as a path
    assert (document.page_count, document.size_bytes) == (2, len(before))
    assert original.read_bytes() == before
    assert app.library.path(document).read_bytes() == before
    assert list(app.settings.incoming_dir.iterdir()) == []


def test_the_same_content_is_one_document(start: Start, tmp_path: Path) -> None:
    app = start()
    source = pdf_with_text(tmp_path / "cats.pdf", CATS)
    first = add(app, source, "one.pdf")
    assert add(app, source, "two.pdf").id == first.id
    assert [document.name for document in app.library.documents()] == ["one.pdf"]


def test_problem_files(start: Start, tmp_path: Path) -> None:
    app = start()
    incoming = app.library.incoming_file()
    incoming.write_text("hello")
    with pytest.raises(TokenlessError) as caught:
        app.library.add(incoming, "fake.pdf")
    assert caught.value.code is ErrorCode.UNSUPPORTED_FILE_TYPE
    assert not incoming.exists()
    assert app.library.documents() == []

    locked = add(app, LOCKED_PDF)
    assert (locked.state, locked.error_code) == (DocumentState.FAILED, "PDF_ENCRYPTED")
    app.library.retry(locked.id)
    wait(lambda: app.library.document(locked.id).state is DocumentState.FAILED)
    with pytest.raises(AppError) as shown:
        app.reader.picture(locked.id, 1, 800)
    assert shown.value.code is AppErrorCode.PAGE_UNAVAILABLE


def test_scanned_pages_are_reported(start: Start) -> None:
    document = add(start(), FIXTURES / "mixed_scanned.pdf")
    assert document.state is DocumentState.READY
    assert document.pages_without_text


def test_documents_survive_a_restart(start: Start, tmp_path: Path) -> None:
    app = start()
    document = add(app, pdf_with_text(tmp_path / "cats.pdf", CATS))
    app.close()
    # As if the last run had ended while it was reading.
    app.library.store.update_document(document.id, state="indexing")
    again = start()
    wait(lambda: again.library.document(document.id).semantic)
    assert again.search.search("cat").passages[0].document_id == document.id


def test_a_lost_index_is_rebuilt(start: Start, tmp_path: Path) -> None:
    app = start()
    document = add(app, pdf_with_text(tmp_path / "cats.pdf", CATS))
    app.library.indexes.delete(document.content_hash)
    with pytest.raises(AppError) as caught:
        app.library.load_index(document)
    assert caught.value.code is AppErrorCode.NOT_READY
    wait(lambda: app.library.document(document.id).semantic)
    assert app.search.search("cat").passages


def test_deletion_leaves_no_text_behind(start: Start, tmp_path: Path) -> None:
    app = start()
    original = pdf_with_text(tmp_path / "cats.pdf", CATS)
    document = add(app, original, "Private cats.pdf")
    kept = add(app, pdf_with_text(tmp_path / "taxes.pdf", TAXES))
    app.workspace.ask("Where does the cat sleep?")
    app.reader.picture(document.id, 1, 800)

    def stored(text: str) -> list[str]:
        files = (path for path in app.settings.data_dir.rglob("*") if path.is_file())
        return [path.name for path in files if text.encode() in path.read_bytes()]

    assert stored("windowsill")
    app.delete_document(document.id)
    assert stored("windowsill") == []
    assert stored("Private cats") == []
    assert [item.id for item in app.library.documents()] == [kept.id]
    assert not app.library.path(document).exists()
    assert original.exists()
    assert app.search.search("windowsill", None, "bm25").passages == ()
    with pytest.raises(AppError):
        app.reader.picture(document.id, 1, 800)

    assert app.delete_everything() == 1
    assert app.library.documents() == []
    assert app.workspace.conversations() == []
    assert list(app.settings.documents_dir.iterdir()) == []


def test_deletion_while_vectors_are_made(start: Start, tmp_path: Path) -> None:
    class Slow(FakeEmbedder):
        def embed_passages(self, texts: Sequence[str]) -> list[list[Vector]]:
            time.sleep(0.5)
            return super().embed_passages(texts)

    app = start(Slow)
    document = add(app, pdf_with_text(tmp_path / "cats.pdf", CATS), semantic=False)
    wait(lambda: app.library.activity(document.id))
    app.delete_document(document.id)
    wait(lambda: app.library.activity(document.id) is None)
    assert app.library.documents() == []
    assert document.index_key is not None
    assert app.library.indexes.load(document.index_key) is None


# Search and workspace


def test_search_across_documents(start: Start, tmp_path: Path) -> None:
    app = start()
    cats, taxes = two_documents(app, tmp_path)
    result = app.search.search("When must the tax return be filed?")
    assert (result.method, result.searched) == ("hybrid", 2)
    best = result.passages[0]
    assert (best.document_id, best.pages) == (taxes.id, (1,))
    assert ("tax", True) in best.excerpt
    assert app.search.search("cat", None, "bm25").passages[0].pages == (1, 2)
    assert app.search.search("cat", None, "semantic").passages[0].document_id == cats.id
    assert app.search.search("cat", [taxes.id], "bm25").passages == ()
    assert app.search.search("cat", []).searched == 0
    with pytest.raises(AppError):
        app.search.search("  ")
    with pytest.raises(AppError):
        app.search.search("cat", None, "magic")


def test_search_without_a_model(start: Start, tmp_path: Path) -> None:
    app = start(_no_model)
    add(app, pdf_with_text(tmp_path / "cats.pdf", CATS), semantic=False)
    assert app.library.semantic_problem() == "Not installed."
    assert app.search.search("cat").method == "bm25"
    asked = app.search.search("cat", None, "semantic")
    assert asked.method == "bm25"
    assert "not available" in asked.notes[0]


def test_evidence_without_a_model_is_not_called_an_answer(start: Start, tmp_path: Path) -> None:
    app = start()
    cats, _ = two_documents(app, tmp_path)
    conversation, turn = app.workspace.ask("Where does the cat sleep?")
    assert turn.answer is None
    assert turn.answer_model is None
    assert turn.evidence[0].document_id == cats.id
    assert turn.evidence[0].pages == (1, 2)
    assert 0 < turn.context_tokens <= app.settings.context_tokens
    assert app.workspace.turns(conversation) == [turn]
    assert CATS in app.workspace.prompt(turn.id)
    same, _ = app.workspace.ask("And the tax?", None, conversation)
    assert same == conversation
    assert len(app.workspace.turns(conversation)) == 2
    with pytest.raises(AppError):
        app.workspace.ask("cat", [])
    app.workspace.delete(conversation)
    with pytest.raises(AppError):
        app.workspace.turns(conversation)


def test_a_question_without_a_match(start: Start, tmp_path: Path) -> None:
    app = start(_no_model)
    add(app, pdf_with_text(tmp_path / "cats.pdf", CATS), semantic=False)
    _, turn = app.workspace.ask("zebra")
    assert (turn.status, turn.evidence) == ("no_match", ())


def test_a_long_document_stays_within_the_budget(start: Start) -> None:
    app = start()
    add(app, FIXTURES / "research_two_column.pdf")
    _, turn = app.workspace.ask("What method and results does the paper report?")
    assert turn.evidence
    assert turn.context_tokens <= app.settings.context_tokens


class LocalModel:
    model_id = "test-model"

    def __init__(self, answer: str | None) -> None:
        self.answer = answer
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.answer is None:
            raise RuntimeError(prompt)
        return self.answer


def test_a_local_model_can_be_connected(start: Start, tmp_path: Path) -> None:
    model = LocalModel("On the windowsill [1].")
    app = start(provider=model)
    two_documents(app, tmp_path)
    _, turn = app.workspace.ask("Where does the cat sleep?")
    assert (turn.answer, turn.answer_model) == ("On the windowsill [1].", "test-model")
    assert CATS in model.prompts[0]
    assert turn.evidence  # always shown too
    model.answer = None
    _, failed = app.workspace.ask("Where does the cat sleep?")
    assert failed.answer is None
    assert failed.answer_error
    assert failed.evidence


# Reader


def test_a_citation_is_marked_on_its_page(start: Start, tmp_path: Path) -> None:
    app = start()
    cats, _ = two_documents(app, tmp_path)
    found = app.search.search("cat windowsill").passages[0]
    marks, complete = app.reader.marks(cats.id, found.spans)
    assert complete
    assert list(marks) == [1, 2]
    rects = marks[2]
    # Drawn at (72, 742) on a page of 595 x 842 points.
    assert rects[0].x == pytest.approx(72 / 595, abs=0.01)
    assert rects[0].y < 100 / 842 < rects[0].y + rects[0].height
    assert app.reader.find(cats.id, "WARM windowsill") == [(2, 1)]
    assert len(app.reader.find_on_page(cats.id, 2, "warm windowsill")) == 1
    assert app.reader.lines(cats.id, 2)[0][0] == CATS


@pytest.fixture
def renderer() -> Iterator[PageRenderer]:
    made = PageRenderer()
    yield made
    made.close()


def _rotated(folder: Path) -> Path:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    page = PdfReader(pdf_with_text(folder / "plain.pdf", CATS)).pages[0]
    page.rotate(90)
    writer.add_page(page)
    path = folder / "rotated.pdf"
    writer.write(path)
    return path


def test_pictures_and_positions_of_a_rotated_page(renderer: PageRenderer, tmp_path: Path) -> None:
    path = _rotated(tmp_path)
    assert renderer.layout(path) == [(842, 595)]
    picture = renderer.picture(path, 1, 842)
    assert picture.startswith(b"\x89PNG")
    assert struct.unpack(">II", picture[16:24]) == (842, 595)
    # The first letter was near the top left, so it is near the top right after the rotation.
    x0, y0, x1, y1 = renderer.text(path, 1).box(0)
    assert x0 / 10_000 < (842 - 100) / 842 < x1 / 10_000 + 0.02
    assert y0 / 10_000 < 0.15 < y1 / 10_000 + 0.05


def test_the_renderer_recovers(renderer: PageRenderer, tmp_path: Path) -> None:
    path = pdf_with_text(tmp_path / "a.pdf", "one", "two")
    renderer.picture(path, 1, 400)
    renderer._process.kill()
    renderer._process.join()
    assert renderer.picture(path, 2, 400).startswith(b"\x89PNG")
    with pytest.raises(AppError, match="no such page"):
        renderer.picture(path, 3, 400)
    with pytest.raises(AppError):
        renderer.layout(tmp_path / "missing.pdf")
    assert len(renderer.layout(path)) == 2


def test_a_hanging_page_is_given_up(tmp_path: Path) -> None:
    path = pdf_with_text(tmp_path / "a.pdf", "one")
    renderer = PageRenderer(seconds=30)
    renderer.layout(path)
    renderer._seconds = 0.0
    try:
        with pytest.raises(AppError):
            renderer.picture(path, 1, 3200)
        renderer._seconds = 30
        assert renderer.picture(path, 1, 400)
    finally:
        renderer.close()


def test_too_large_pictures_are_made_smaller(renderer: PageRenderer, tmp_path: Path) -> None:
    path = pdf_with_text(tmp_path / "a.pdf", "one")
    picture = renderer.picture(path, 1, 20_000)
    width, height = struct.unpack(">II", picture[16:24])
    assert width * height < 25_000_000


def test_the_renderer_has_limits(tmp_path: Path) -> None:
    # Far from what each picture needs, because the limit is not exact: the system reserves memory
    # in large blocks, and on macOS a process can also use some that it had before the limit.
    renderer = PageRenderer(Limits(max_memory_bytes=128 * 1024 * 1024))
    try:
        path = pdf_with_text(tmp_path / "a.pdf", "one")
        with pytest.raises(AppError):
            renderer.picture(path, 1, 20_000)  # needs four copies of 72 MB
        renderer._limits = Limits()
        assert renderer.picture(path, 1, 200)
    finally:
        renderer.close()


# HTTP


class Client:
    def __init__(self, server: LocalServer) -> None:
        self.port = int(server.start_url.split(":")[2].split("/")[0])
        status, headers, _ = self.raw("GET", server.start_url.split(str(self.port), 1)[1])
        assert status == 303
        self.cookie = headers["set-cookie"].split(";")[0]

    def raw(
        self,
        method: str,
        path: str,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            connection.request(method, path, body, headers or {})
            reply = connection.getresponse()
            found = {name.lower(): value for name, value in reply.getheaders()}
            return reply.status, found, reply.read()
        finally:
            connection.close()

    def json(self, method: str, path: str, body: object = None) -> tuple[int, Any]:
        data = None if body is None else json.dumps(body).encode()
        status, _, reply = self.raw(method, path, data, {"cookie": self.cookie})
        return status, json.loads(reply)

    def upload(self, data: bytes, name: str) -> tuple[int, Any]:
        headers = {"cookie": self.cookie, "x-file-name": quote(name)}
        status, _, reply = self.raw("POST", "/api/documents", data, headers)
        return status, json.loads(reply)


@pytest.fixture
def served(start: Start) -> Iterator[tuple[Client, Application]]:
    app = start()
    server = LocalServer(create_app(app))
    server.start()
    yield Client(server), app
    server.stop()


def test_the_whole_way_over_http(served: tuple[Client, Application], tmp_path: Path) -> None:
    client, _ = served
    data = pdf_with_text(tmp_path / "a.pdf", INTRO, CATS).read_bytes()
    status, reply = client.upload(data, "Été – cats.pdf")
    assert (status, reply["new"]) == (201, True)
    key = reply["document"]["id"]
    assert client.upload(data, "again.pdf")[0] == 200
    wait(lambda: client.json("GET", "/api/state")[1]["documents"][0]["semantic"])
    (document,) = client.json("GET", "/api/state")[1]["documents"]
    assert (document["name"], document["page_count"]) == ("Été – cats.pdf", 2)
    assert "content_hash" not in document

    _, made = client.json("POST", "/api/collections", {"name": "Pets"})
    member = {"document_id": key, "member": True}
    assert client.json("POST", f"/api/collections/{made['id']}/members", member)[0] == 200

    _, found = client.json("POST", "/api/search", {"query": "cat", "document_ids": None})
    spans = found["passages"][0]["spans"]
    _, marks = client.json("POST", f"/api/documents/{key}/marks", {"spans": spans})
    assert marks["complete"]
    assert list(marks["pages"]) == ["1", "2"]
    assert client.json("GET", f"/api/documents/{key}/layout")[1] == {"pages": [[595, 842]] * 2}
    assert client.json("GET", f"/api/documents/{key}/pages/2/text")[1]["lines"][0][0] == CATS
    path = f"/api/documents/{key}/pages/2/image?width=500"
    status, headers, picture = client.raw("GET", path, headers={"cookie": client.cookie})
    assert (status, headers["content-type"]) == (200, "image/png")
    assert headers["cache-control"] == "no-store"
    assert picture.startswith(b"\x89PNG")

    _, asked = client.json("POST", "/api/questions", {"question": "Where does the cat sleep?"})
    assert asked["turn"]["answer"] is None
    assert asked["turn"]["evidence"][0]["pages"] == [1, 2]
    _, prompt = client.json("GET", f"/api/questions/{asked['turn']['id']}/prompt")
    assert CATS in prompt["prompt"]

    assert client.json("DELETE", f"/api/documents/{key}")[0] == 200
    assert client.json("GET", f"/api/documents/{key}/layout")[0] == 404
    assert client.json("GET", "/api/state")[1]["documents"] == []


def test_only_the_window_is_served(served: tuple[Client, Application]) -> None:
    client, _ = served
    cookie, host = client.cookie, f"127.0.0.1:{client.port}"

    def status(path: str = "/api/state", method: str = "GET", **headers: str) -> int:
        given = {name.replace("_", "-"): value for name, value in headers.items()}
        return client.raw(method, path, headers=given)[0]

    assert status(cookie=cookie) == 200
    assert status(cookie=cookie, origin=f"http://{host}", sec_fetch_site="same-origin") == 200
    assert status() == 403
    assert status("/") == 403
    assert status("/app.js") == 403
    assert status("/start?key=wrong") == 403
    assert status(cookie=cookie.split("=")[0] + "=wrong") == 403
    assert status(cookie=cookie, host="evil.example") == 403
    assert status(cookie=cookie, origin="http://evil.example") == 403
    assert status(cookie=cookie, origin="null") == 403
    assert status(cookie=cookie, sec_fetch_site="same-site") == 403  # another port
    policy = client.raw("GET", "/", headers={"cookie": cookie})[1]["content-security-policy"]
    assert "default-src 'none'" in policy
    assert "connect-src 'self'" in policy


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/search", []),
        ("POST", "/api/search", {}),
        ("POST", "/api/search", {"query": 5}),
        ("POST", "/api/search", {"query": "a", "document_ids": "all"}),
        ("POST", "/api/questions", {"question": "x" * 2001}),
        ("POST", "/api/collections", {"name": " \n "}),
        ("POST", "/api/documents/x/marks", {"spans": [["1", "a"]]}),
        ("PATCH", "/api/preferences", {"theme": "neon"}),
        ("POST", "/api/privacy/delete-everything", {}),
    ],
)
def test_malformed_requests(
    served: tuple[Client, Application], method: str, path: str, body: object
) -> None:
    status, reply = served[0].json(method, path, body)
    assert status == 400
    assert reply["error"]["message"]


def test_paths_do_not_leave_the_interface(served: tuple[Client, Application]) -> None:
    client, _ = served
    for path in (
        "/../cli.py",
        "/%2e%2e/cli.py",
        "/..%2fcli.py",
        "/api/documents/..%2f..%2fx/layout",
    ):
        assert client.raw("GET", path, headers={"cookie": client.cookie})[0] in (403, 404), path


def test_logs_have_no_content(
    served: tuple[Client, Application], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    client, _ = served
    with caplog.at_level(logging.DEBUG):
        client.upload(pdf_with_text(tmp_path / "a.pdf", CATS).read_bytes(), "patient-smith.pdf")
        wait(lambda: client.json("GET", "/api/state")[1]["documents"][0]["semantic"])
        client.json("POST", "/api/search", {"query": "windowsill"})
    assert "index_built" in caplog.text
    for secret in ("windowsill", "smith", client.cookie.split("=")[1]):
        assert secret not in caplog.text


def test_the_command_line_starts_and_stops_the_service(tmp_path: Path) -> None:
    command = [sys.executable, "-m", "tokenless_desktop", "--no-window", "--keywords-only"]
    process = subprocess.Popen(  # noqa: S603 - our own program
        [*command, "--data-dir", str(tmp_path)], stdout=subprocess.PIPE, text=True
    )
    try:
        assert process.stdout is not None
        process.stdout.readline()
        port = int(process.stdout.readline().split(":")[2].split("/")[0])
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        connection.request("GET", "/")
        assert connection.getresponse().status == 403  # running, and closed without the key
        connection.close()
        if sys.platform != "win32":  # there is no such signal for one process there
            process.send_signal(signal.SIGTERM)
            assert process.wait(15) == 0
    finally:
        process.kill()
        process.communicate()


def test_a_damaged_library_is_explained(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "desktop").mkdir()
    (tmp_path / "desktop" / "library.sqlite3").write_bytes(b"damaged" * 500)
    assert main(["--no-window", "--data-dir", str(tmp_path)]) == 1
    assert capsys.readouterr().err.startswith("STORAGE_FAILED: ")


# Failures and repairs


def test_a_library_without_its_model_still_finds_words(start: Start, tmp_path: Path) -> None:
    app = start()
    add(app, pdf_with_text(tmp_path / "cats.pdf", CATS))
    app.close()
    again = start(_no_model)
    assert again.search.search("cat").method == "bm25"
    assert again.search.search("cat").passages
    assert again.workspace.ask("Where does the cat sleep?")[1].evidence
    asked = again.search.search("cat", None, "hybrid")
    assert asked.method == "bm25"
    assert "not available" in asked.notes[0]


@pytest.mark.parametrize(
    "damage",
    [
        "UPDATE documents SET body = '{' WHERE key = ?",
        "UPDATE vectors SET data = x'00' WHERE key = ?",
        "UPDATE vectors SET windows = '[' WHERE key = ?",
    ],
)
def test_a_damaged_index_is_replaced(start: Start, tmp_path: Path, damage: str) -> None:
    app = start()
    cats, taxes = two_documents(app, tmp_path)
    with closing(sqlite3.connect(app.settings.index_path)) as db, db:
        db.execute(damage, (cats.index_key,))
    found = app.search.search("tax")
    assert found.passages[0].document_id == taxes.id
    assert any("being read again" in note for note in found.notes)
    wait(lambda: app.library.document(cats.id).semantic)
    assert app.search.search("windowsill").passages[0].document_id == cats.id


def test_an_unreadable_index_file_is_an_error(start: Start, tmp_path: Path) -> None:
    app = start()
    document = add(app, pdf_with_text(tmp_path / "cats.pdf", CATS))
    app.settings.index_path.write_bytes(b"damaged" * 500)
    with pytest.raises(TokenlessError) as caught:
        app.search.search("cat", None, "bm25")
    assert caught.value.code is ErrorCode.INDEX_UNAVAILABLE
    assert app.library.document(document.id).state is DocumentState.READY


def test_only_one_application_uses_a_library(start: Start, tmp_path: Path) -> None:
    app = start()
    incoming = app.library.incoming_file()
    incoming.write_bytes(b"half of an upload")
    command = [sys.executable, "-m", "tokenless_desktop", "--no-window", "--keywords-only"]
    second = subprocess.run(  # noqa: S603 - our own program
        [*command, "--data-dir", str(app.settings.home)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert second.returncode == 1
    assert second.stderr.startswith("ALREADY_RUNNING: ")
    with pytest.raises(AppError):
        start()
    assert incoming.exists()
    app.close()
    start()


@pytest.mark.parametrize("failed", [True, False])
def test_adding_a_file_again_restores_its_copy(
    start: Start, tmp_path: Path, *, failed: bool
) -> None:
    app = start()
    source = pdf_with_text(tmp_path / "cats.pdf", CATS)
    document = add(app, source)
    app.library.path(document).unlink()
    if failed:
        app.library.store.update_document(document.id, state="failed", semantic=False)
    again = add(app, source)
    assert again.id == document.id
    assert again.state is DocumentState.READY
    assert app.library.path(document).read_bytes() == source.read_bytes()
    assert app.search.search("cat").passages


def test_a_failed_preparation_can_be_repeated(start: Start, tmp_path: Path) -> None:
    class Once(FakeEmbedder):
        failed = False

        def embed_passages(self, texts: Sequence[str]) -> list[list[Vector]]:
            if not Once.failed:
                Once.failed = True
                raise OSError("no space")
            return super().embed_passages(texts)

    app = start(Once)
    document = add(app, pdf_with_text(tmp_path / "cats.pdf", CATS), semantic=False)

    def failed() -> bool:
        activity = app.library.activity(document.id)
        return activity is not None and activity.stage == "embedding_failed"

    wait(failed)
    assert app.search.search("cat").method == "bm25"
    app.library.retry(document.id)
    wait(lambda: app.library.document(document.id).semantic)
    assert app.library.activity(document.id) is None
    assert app.search.search("cat").method == "hybrid"


def test_an_unexpected_error_is_logged_without_its_text(
    served: tuple[Client, Application],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object) -> None:
        raise ValueError("windowsill")

    client, app = served
    monkeypatch.setattr(type(app.reader), "layout", fail)
    with caplog.at_level(logging.DEBUG):
        status, reply = client.json("GET", "/api/documents/x/layout")
    assert (status, reply["error"]["code"]) == (500, "UNEXPECTED")
    assert "ValueError" in caplog.text
    assert "windowsill" not in caplog.text
    assert client.json("GET", "/api/state")[0] == 200
