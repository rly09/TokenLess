"""Worker processes: limits, failures, clean-up and independence of jobs (ADR-013)."""

from __future__ import annotations

import json
import multiprocessing
import multiprocessing.util
import os
import random
import signal
import subprocess
import sys
import tempfile
import time
import zlib
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

import worker_fakes as fakes
from helpers import FIXTURE_NAMES, FIXTURES, pdf_from_objects, pdf_with_text, stream
from tokenless_core import Document, ErrorCode, Limits, TokenlessError, ingest
from tokenless_core.models import Page
from tokenless_core.parsers import IsolatedParser, Parser, PdfiumParser, _worker, isolated
from tokenless_core.parsers._drawings import MAX_DRAWINGS
from tokenless_core.parsers._wire import InvalidResponseError, decode, encode_pages

WINDOWS = sys.platform == "win32"
GOOD_DRAWING = [[[0, 0, 5, 5], True]]
GOOD_PAGE = [1, 10.0, 10.0, "text", [], True, False, [], [[[0, 0, 5, 5], True]], [[0, 5, 9, 5]]]


@pytest.fixture(autouse=True)
def temporary_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """After every test, successful or not, no file and no process may be left."""
    # The barrier of a test may need Python's own scratch folder, which stays until Python ends.
    # Create it outside the checked folder, so that the check below allows no exception.
    multiprocessing.util.get_temp_dir()
    folder = tmp_path / "system-temp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    yield folder
    assert list(folder.iterdir()) == []
    assert multiprocessing.active_children() == []


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    return pdf_with_text(tmp_path / "small.pdf", "one", "two")


def run(path: Path, create: Callable[[], Parser], limits: Limits | None = None) -> Document:
    return ingest(path, limits, IsolatedParser(create, "fake"))


def fail(path: Path, create: Callable[[], Parser], limits: Limits | None = None) -> TokenlessError:
    with pytest.raises(TokenlessError) as caught:
        run(path, create, limits)
    message = caught.value.message
    assert fakes.SECRET not in message
    assert str(path.parent) not in message
    assert "Traceback" not in message
    return caught.value


# Normal and large documents


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_result_is_identical_to_parsing_in_this_process(name: str) -> None:
    path = FIXTURES / f"{name}.pdf"
    assert ingest(path) == ingest(path, parser=PdfiumParser())


def test_large_document_is_identical_and_limited(tmp_path: Path) -> None:
    path = tmp_path / "large.pdf"
    canvas = Canvas(str(path), pagesize=(595, 842), invariant=True, pageCompression=0)
    for page in range(300):
        for row in range(12):
            canvas.drawString(40, 800 - 60 * row, f"page {page} row {row} " + "lorem ipsum " * 6)
        canvas.showPage()
    canvas.save()
    filler = random.Random(0).randbytes(20_000_000)  # noqa: S311 - a big file, not a secret
    path.write_bytes(path.read_bytes() + b"\n%" + filler.replace(b"%%EOF", b"") + b"\n%%EOF")
    document = ingest(path)
    assert len(document.pages) == 300
    assert document == ingest(path, parser=PdfiumParser())
    for limits, code in (
        (Limits(max_pages=299), ErrorCode.PAGE_LIMIT_EXCEEDED),
        (Limits(max_text_chars=100_000), ErrorCode.TEXT_LIMIT_EXCEEDED),
        (Limits(max_file_bytes=20_000_000), ErrorCode.FILE_TOO_LARGE),
    ):
        with pytest.raises(TokenlessError) as caught:
            ingest(path, limits)
        assert caught.value.code is code


def test_application_never_loads_the_pdf_libraries(pdf: Path) -> None:
    code = (
        "import sys; from pathlib import Path; from tokenless_core import ingest\n"
        "print(len(ingest(Path(sys.argv[1])).pages))\n"
        "print(sorted({'pypdfium2', 'pypdfium2_raw', 'pypdf', 'fontTools'} & sys.modules.keys()))"
    )
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [sys.executable, "-c", code, str(pdf)], capture_output=True, text=True, check=True
    )
    assert done.stdout.split("\n")[:2] == ["2", "[]"]


# Limits


def test_timeout_kills_a_worker_that_ignores_signals(pdf: Path, tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    # Long enough for a slow computer to start the worker; the test needs it to be inside `parse`.
    error = fail(pdf, partial(fakes.Hanging, pid_file), Limits(max_seconds=6))
    assert error.code is ErrorCode.TIME_LIMIT_EXCEEDED
    pid = int(pid_file.read_text(encoding="ascii"))
    if not WINDOWS:  # os.kill(pid, 0) is not a harmless question there
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)


def test_memory_limit(pdf: Path) -> None:
    error = fail(pdf, fakes.Greedy, Limits(max_memory_bytes=256 * 1024**2, max_seconds=60))
    assert error.code is ErrorCode.MEMORY_LIMIT_EXCEEDED
    assert "256 MiB" in error.message


def test_decompression_bomb_does_not_reach_this_process(tmp_path: Path) -> None:
    """A page of 600 MB of spaces in a file of 600 KB."""
    packer = zlib.compressobj(9)
    megabyte = b" " * 1024**2
    data = b"".join(packer.compress(megabyte) for _ in range(600)) + packer.flush()
    path = pdf_from_objects(
        tmp_path / "bomb.pdf",
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R>>",
        stream(data, b"/Filter/FlateDecode"),
    )
    with pytest.raises(TokenlessError) as caught:
        ingest(path, Limits(max_memory_bytes=256 * 1024**2, max_seconds=60))
    # PDFium ends its process when it gets no memory, so the reason is not always known.
    assert caught.value.code in (ErrorCode.MEMORY_LIMIT_EXCEEDED, ErrorCode.WORKER_CRASHED)


@pytest.mark.skipif(sys.platform != "win32" and os.geteuid() == 0, reason="not enforced for root")
def test_worker_cannot_start_processes(pdf: Path) -> None:
    assert fail(pdf, fakes.Launching).code is ErrorCode.PDF_CORRUPT


@pytest.mark.skipif(WINDOWS, reason="there the size is checked after writing")
def test_worker_cannot_fill_the_disk(pdf: Path, tmp_path: Path) -> None:
    create = partial(fakes.Filling, tmp_path / "filler")
    assert fail(pdf, create, Limits(max_text_chars=10)).code is ErrorCode.PDF_CORRUPT


@pytest.mark.skipif(WINDOWS, reason="uses a job object, which the memory and process tests cover")
def test_every_limit_is_in_force_in_the_worker(pdf: Path) -> None:
    assert run(pdf, fakes.CheckingLimits, Limits(max_seconds=8)).pages[0].raw_text == "done"


@pytest.mark.skipif(sys.platform == "win32", reason="no such limit there")
def test_processor_time_is_limited_without_the_application() -> None:
    code = (
        "from tokenless_core.parsers._os_limits import limit_this_process\n"
        "limit_this_process(2**30, 0.5, 2**20)\n"
        "while True: pass"
    )
    done = subprocess.run([sys.executable, "-c", code], check=False, timeout=60)  # noqa: S603
    assert done.returncode == -signal.SIGXCPU


# Failures


@pytest.mark.parametrize(
    ("create", "code"),
    [
        (fakes.Segfault, ErrorCode.WORKER_CRASHED),
        (fakes.Aborting, ErrorCode.WORKER_CRASHED),
        (fakes.Killed, ErrorCode.WORKER_CRASHED),
        (fakes.Raising, ErrorCode.WORKER_CRASHED),
        (fakes.Unreportable, ErrorCode.WORKER_CRASHED),
        (fakes.SilentExit, ErrorCode.WORKER_INVALID_RESPONSE),
        (partial(fakes.Forged, b""), ErrorCode.WORKER_INVALID_RESPONSE),
        (partial(fakes.Forged, b"\x80\x04}."), ErrorCode.WORKER_INVALID_RESPONSE),  # a pickle
    ],
    ids=["segfault", "abort", "killed", "exception", "own-error", "no-answer", "empty", "pickle"],
)
def test_worker_failures(
    pdf: Path, create: Callable[[], Parser], code: ErrorCode, capfd: pytest.CaptureFixture[str]
) -> None:
    assert fail(pdf, create).code is code
    assert fakes.SECRET not in "".join(capfd.readouterr())


def test_the_model_for_malformed_answers_is_itself_accepted() -> None:
    """Otherwise the next test would pass for the wrong reason."""
    answer = {"version": 2, "pages": [GOOD_PAGE]}
    page = decode(json.dumps(answer).encode(), Limits(max_pages=3, max_text_chars=100))[0]
    assert isinstance(page, Page)
    assert (len(page.drawings), len(page.separators)) == (1, 1)


@pytest.mark.parametrize(
    "answer",
    [
        [],
        {},
        {"version": 1, "pages": [GOOD_PAGE]},
        {"version": 2, "pages": []},
        {"version": 2, "pages": [GOOD_PAGE], "extra": 1},
        {"version": 2, "pages": [GOOD_PAGE[:-1]]},
        {"version": 2, "pages": [[2, *GOOD_PAGE[1:]]]},
        {"version": 2, "pages": [[True, *GOOD_PAGE[1:]]]},
        {"version": 2, "pages": [[1, float("nan"), *GOOD_PAGE[2:]]]},
        {"version": 2, "pages": [[1, 10.0, 10.0, 5, *GOOD_PAGE[4:]]]},
        {"version": 2, "pages": [[*GOOD_PAGE[:7], ["free text"], *GOOD_PAGE[8:]]]},
        {"version": 2, "pages": [[1, 10.0, 10.0, "x" * 101, *GOOD_PAGE[4:]]]},
        {"version": 2, "pages": [[n, *GOOD_PAGE[1:]] for n in range(1, 5)]},
        {"version": 2, "pages": [[*GOOD_PAGE[:4], [["b", [0, 0, 1], [], None]], *GOOD_PAGE[5:]]]},
        {"version": 2, "pages": [[*GOOD_PAGE[:8], [[[0, 0, 5], True]], []]]},
        {"version": 2, "pages": [[*GOOD_PAGE[:8], [[[0, 0, 5, 5], 1]], []]]},
        {"version": 2, "pages": [[*GOOD_PAGE[:8], GOOD_DRAWING * (MAX_DRAWINGS + 1), []]]},
        {"version": 2, "pages": [[*GOOD_PAGE[:9], [[0, 5, "9", 5]]]]},
        {"version": 2, "pages": [[*GOOD_PAGE[:9], [[0, 5, 9, 5]] * (MAX_DRAWINGS + 1)]]},
        {"version": 2, "error": ["PDF_CORRUPT", "page"]},
        {"version": 2, "error": ["PDF_CORRUPT", 99]},
        {"version": 2, "error": ["WORKER_CRASHED", None]},
        {"version": 2, "error": ["no such code", None]},
    ],
)
def test_malformed_answers_are_rejected(answer: object) -> None:
    with pytest.raises(InvalidResponseError):
        decode(json.dumps(answer).encode(), Limits(max_pages=3, max_text_chars=100))


@pytest.mark.parametrize("data", [b"[" * 100_000, b"\xff\xfe\x00", b'{"version":1e999}'])
def test_unreadable_answers_are_rejected(data: bytes) -> None:
    with pytest.raises(InvalidResponseError):
        decode(data, Limits())


@pytest.mark.parametrize("name", ["phase0/financial_tables", "layout/several_figures"])
def test_answers_keep_every_value(name: str) -> None:
    document = ingest(FIXTURES.parent / f"{name}.pdf", parser=PdfiumParser())
    assert decode(encode_pages(document.pages), Limits()) == document.pages


def test_answer_file_must_be_a_regular_file_of_limited_size(tmp_path: Path) -> None:
    path = tmp_path / "answer"
    path.write_bytes(b"12345")
    assert isolated._read_regular_file(path, 5) == b"12345"
    with pytest.raises(InvalidResponseError):
        isolated._read_regular_file(path, 4)
    if sys.platform != "win32":  # links need special rights there, and there are no such pipes
        (tmp_path / "link").symlink_to(path)
        with pytest.raises(OSError, match="link"):
            isolated._read_regular_file(tmp_path / "link", 5)
        os.mkfifo(tmp_path / "pipe")
        with pytest.raises(InvalidResponseError):
            isolated._read_regular_file(tmp_path / "pipe", 5)


def test_forbidden_start_is_explained(pdf: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The processes of a multiprocessing pool may not have children."""
    config = multiprocessing.current_process()._config  # type: ignore[attr-defined]
    monkeypatch.setitem(config, "daemon", True)
    error = fail(pdf, fakes.Fake)
    assert error.code is ErrorCode.WORKER_START_FAILED
    assert error.retryable


def test_script_without_main_guard_gets_an_explanation(pdf: Path, tmp_path: Path) -> None:
    script = tmp_path / "script.py"
    script.write_text(
        "import sys\nfrom pathlib import Path\nfrom tokenless_core import ingest\n"
        "ingest(Path(sys.argv[1]))\n",
        encoding="utf-8",
    )
    done = subprocess.run(  # noqa: S603 - fixed arguments
        [sys.executable, str(script), str(pdf)], capture_output=True, text=True, check=False
    )
    assert done.returncode == 1
    assert '__name__ == "__main__"' in done.stderr


def test_unusable_temporary_folder_is_a_structured_error(
    pdf: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(tempfile, "tempdir", str(tmp_path / "missing"))
        assert fail(pdf, fakes.Fake).code is ErrorCode.WORKER_START_FAILED


# Clean-up and independence


def test_worker_cleans_up_if_the_application_ends_before_the_start(tmp_path: Path) -> None:
    """The application is gone if the gate is closed without having been opened."""
    folder = tmp_path / "job"
    folder.mkdir()
    (folder / _worker.INPUT_NAME).write_bytes(b"content")
    context = multiprocessing.get_context("spawn")
    gate, opener = context.Pipe(duplex=False)
    process = context.Process(
        target=_worker.run, args=(gate, str(folder), Limits(), fakes.Fake), daemon=True
    )
    process.start()
    gate.close()
    opener.close()
    process.join(60)
    assert process.exitcode == _worker.EXIT_PARSER_FAILED
    assert not folder.exists()


def test_interruption_of_the_application_stops_the_worker(
    pdf: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(*_: object) -> list[object]:
        raise KeyboardInterrupt

    monkeypatch.setattr(isolated, "wait", interrupted)
    with pytest.raises(KeyboardInterrupt):
        run(pdf, fakes.Greedy)


def wait_until(condition: Callable[[], bool]) -> None:
    """For events in processes that are not our children, which offer nothing to wait on."""
    deadline = time.monotonic() + 60
    while not condition():
        assert time.monotonic() < deadline, "the expected event did not happen"
        time.sleep(0.02)


@pytest.mark.skipif(WINDOWS, reason="the system ends the worker, but its files may stay")
def test_worker_ends_and_cleans_up_when_the_application_is_killed(
    pdf: Path, tmp_path: Path, temporary_folder: Path
) -> None:
    code = (
        "import sys; from functools import partial; from pathlib import Path\n"
        "sys.path.insert(0, sys.argv[3])\n"
        "import worker_fakes; from tokenless_core import ingest\n"
        "from tokenless_core.parsers import IsolatedParser\n"
        "create = partial(worker_fakes.Hanging, Path(sys.argv[2]))\n"
        "ingest(Path(sys.argv[1]), parser=IsolatedParser(create))"
    )
    pid_file = tmp_path / "pid"
    arguments = [str(pdf), str(pid_file), str(Path(__file__).parents[1])]
    application = subprocess.Popen(  # noqa: S603 - fixed arguments
        [sys.executable, "-c", code, *arguments],
        env={**os.environ, "TMPDIR": str(temporary_folder)},
    )
    try:
        wait_until(pid_file.exists)
        assert list(temporary_folder.iterdir()) != []
    finally:
        application.kill()
        application.wait()
    wait_until(lambda: list(temporary_folder.iterdir()) == [])


def test_jobs_run_at_the_same_time_and_a_crash_affects_no_other(pdf: Path) -> None:
    barrier = multiprocessing.get_context("spawn").Barrier(3)
    with ThreadPoolExecutor(3) as pool:
        crash = pool.submit(fail, pdf, partial(fakes.CrashAfterMeeting, barrier))
        others = [pool.submit(run, pdf, partial(fakes.Meeting, barrier)) for _ in range(2)]
        assert crash.result().code is ErrorCode.WORKER_CRASHED
        assert [job.result().pages[0].raw_text for job in others] == ["done", "done"]


def test_threads_get_the_result_of_their_own_document() -> None:
    paths = [FIXTURES / f"{name}.pdf" for name in FIXTURE_NAMES]
    with ThreadPoolExecutor(4) as pool:
        documents = list(pool.map(ingest, paths))
    assert documents == [ingest(path, parser=PdfiumParser()) for path in paths]


# Hostile content


def test_scripts_and_launch_actions_in_a_pdf_do_nothing(tmp_path: Path) -> None:
    """The PDFium build has no JavaScript engine, and nothing asks it to run actions."""
    from pypdfium2.version import PDFIUM_INFO

    assert not {"V8", "XFA"} & set(PDFIUM_INFO.flags)
    target = tmp_path / "launched"
    path = pdf_from_objects(
        tmp_path / "script.pdf",
        b"<</Type/Catalog/Pages 2 0 R/OpenAction 6 0 R/AA<</WC 7 0 R>>>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/AA<</O 7 0 R>>"
        b"/Resources<</Font<</F1 5 0 R>>>>>>",
        stream(b"BT /F1 10 Tf 72 700 Td (visible) Tj ET"),
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</S/JavaScript/JS(while\\(true\\){})>>",
        b"<</S/Launch/F(/usr/bin/touch)/P(" + str(target).encode() + b")>>",
    )
    assert ingest(path, Limits(max_seconds=60)).pages[0].raw_text == "visible"
    assert not target.exists()


def test_file_name_is_not_used(tmp_path: Path) -> None:
    path = pdf_with_text(tmp_path / "$(touch x);..%2f'\u202efdp.pdf", "text")
    assert ingest(path).pages[0].raw_text == "text"
