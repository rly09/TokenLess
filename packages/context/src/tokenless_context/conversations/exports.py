"""Reads an export file piece by piece, with limits, without unpacking anything to the disk.

An export can be larger than the memory and can come from anyone. So the list of conversations is
cut into its elements by a small scanner, and only one element at a time is given to `json`.
"""

from __future__ import annotations

import codecs
import io
import json
import re
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO, NoReturn

from tokenless_context.conversations import chatgpt, claude
from tokenless_context.conversations.model import Conversation
from tokenless_context.errors import PackError, PackErrorCode

MAX_BYTES = 2 * 1024**3  # of all conversation files in one export, unpacked
MAX_CHARACTERS = 64 * 1024**2  # of one conversation
MAX_MARKS = 4_000_000  # quotation marks, brackets and commas of one conversation: bounds memory
MAX_DEPTH = 100
_MAX_DIRECTORY = 16 * 1024**2  # bytes of the list of files in an archive
_MAX_FILES = 1000
_PIECE = 1024**2

_CONVERSATIONS = re.compile(r"conversations(-\d{1,6})?\.json")
_STRING = re.compile(r'(?:[^"\\]++|\\.)*+', re.DOTALL)
_SPACE = re.compile(r"[ \t\r\n]+")
_MARK = re.compile(r'["{}\[\],]')
_FORMATS = (chatgpt, claude)
_SUPPORTED = (
    "TokenLess reads the official exports of ChatGPT and Claude: the ZIP, or conversations.json "
    "from it."
)


@dataclass(frozen=True, slots=True)
class Refused:
    """A conversation that could not be imported. The reason never repeats its content."""

    place: str  # such as "conversations.json, conversation 12"
    reason: str


class TooLargeError(Exception):
    pass


def read_export(path: Path) -> Iterator[Conversation | Refused]:
    """Every conversation, or why it is refused. Damage of the whole file is a `PackError`, which
    can come after some conversations, so nothing should be kept before the end."""
    known = False
    waiting: list[Refused] = []  # until it is clear that this is an export at all
    for name, elements in _files(path):
        for number, element in enumerate(elements, 1):
            found = _conversation(element, f"{name}, conversation {number}")
            if isinstance(found, Conversation) and not known:
                known = True
                yield from waiting
            if known:
                yield found
            elif isinstance(found, Refused) and len(waiting) < 1000:
                waiting.append(found)
    if waiting and not known:
        if all(item.reason == _UNKNOWN for item in waiting):
            raise _unsupported(f"The format of this file is not known. {_SUPPORTED}")
        yield from waiting


_UNKNOWN = "its format is not known"


def _conversation(element: str | None, place: str) -> Conversation | Refused:
    if element is None:
        return Refused(place, "it is too large")
    try:
        item = json.loads(element, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        return Refused(place, "it is not valid JSON")
    for format_ in _FORMATS:
        if isinstance(item, dict) and format_.matches(item):
            found = format_.read(item)
            return found if found.messages else Refused(place, "it has no messages")
    return Refused(place, _UNKNOWN)


def _no_constant(_: str) -> NoReturn:
    raise ValueError


# --- Files ---


def _files(path: Path) -> Iterator[tuple[str, Iterator[str | None]]]:
    """Name and elements of each file with conversations."""
    with _file_errors():
        if not path.is_file():  # also a pipe or device, which might never end
            raise PackError(
                PackErrorCode.FILE_UNREADABLE, f"The path is not a readable file. {_SUPPORTED}"
            )
        with path.open("rb") as file:
            is_archive = file.read(4) == b"PK\x03\x04"
            file.seek(0)
            if not is_archive:
                yield "The file", elements(_text(_pieces(file, [MAX_BYTES])))
                return
            yield from _members(_Bounded(file))


def _members(file: _Bounded) -> Iterator[tuple[str, Iterator[str | None]]]:
    """Only by their names. Nothing is written to the disk, so the folders do not matter."""
    with zipfile.ZipFile(file) as archive:
        members = [
            (match[0], info)
            for info in archive.infolist()
            if (match := _CONVERSATIONS.fullmatch(info.filename.replace("\\", "/").split("/")[-1]))
        ]
        if not members:
            raise _unsupported(f"The archive has no file conversations.json. {_SUPPORTED}")
        if len(members) > _MAX_FILES:
            raise _too_large("The archive has too many files with conversations.")
        left = [MAX_BYTES]
        for name, info in members:
            if info.flag_bits & 1:
                raise _unsupported("The archive has a password. Unpack it first.")
            with archive.open(info) as member:
                yield name, elements(_text(_pieces(member, left)))


@contextmanager
def _file_errors() -> Iterator[None]:
    try:
        yield
    except TooLargeError:
        raise _too_large("The archive has too many files.") from None
    except NotImplementedError:
        raise _unsupported("The archive is packed in a way that cannot be read.") from None
    except OSError as error:
        raise PackError(PackErrorCode.FILE_UNREADABLE, "The file could not be read.") from error
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, ValueError) as error:
        raise _damaged("The archive is damaged.") from error


class _Bounded(io.BufferedReader):
    """`zipfile` reads the list of files at once, however long the archive says that it is."""

    def __init__(self, file: IO[bytes]) -> None:
        super().__init__(io.FileIO(file.fileno(), closefd=False))

    def read(self, size: int | None = -1, /) -> bytes:
        if size is None or size < 0:
            size = _MAX_DIRECTORY + 1
        if size > _MAX_DIRECTORY + 1:
            raise TooLargeError
        data = super().read(size)
        if len(data) > _MAX_DIRECTORY:
            raise TooLargeError
        return data


def _pieces(file: IO[bytes], left: list[int]) -> Iterator[bytes]:
    """`left` is what may still be read, and is shared by the files of an archive. The sizes that
    an archive names are not trusted."""
    while True:
        with _file_errors():  # here, because the reading happens when the caller asks for more
            data = file.read(_PIECE)
        if not data:
            return
        left[0] -= len(data)
        if left[0] < 0:
            raise _too_large(f"The export is larger than {MAX_BYTES // 1024**3} GiB.")
        yield data


def _text(pieces: Iterator[bytes]) -> Iterator[str]:
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    try:
        for piece in pieces:
            yield decoder.decode(piece)
        yield decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        raise _damaged("The file is not UTF-8 text.") from None


# --- Scanner ---


def elements(pieces: Iterator[str]) -> Iterator[str | None]:
    """The objects of one JSON list, as text. None stands for one that is too large.

    It finds only where each object begins and ends. Whether it is valid is for `json` to say.
    """
    depth = 0  # 1: in the list, between its objects
    in_string = escaped = False
    ended = False
    wanted = "["  # what may come next outside the objects
    kept: list[str] = []
    size = marks = 0
    too_large = False
    for piece in pieces:
        start = 0  # of the present object in this piece
        at = 0
        end = len(piece)
        while at < end:
            if in_string:
                if escaped:
                    escaped = False
                    at += 1
                    continue
                match = _STRING.match(piece, at)
                at = match.end() if match else at
                if at < end:
                    in_string, escaped = piece[at] == "\\", piece[at] == "\\"
                    at += 1
                continue
            if depth < 2:
                character = piece[at]
                if match := _SPACE.match(piece, at):
                    at = match.end()
                    continue
                if character not in wanted:
                    if depth == 0 and not ended:
                        raise _unsupported(f"The file is not a list of conversations. {_SUPPORTED}")
                    if depth == 1 and "{" in wanted and character not in ",]":
                        raise _unsupported(f"The format of this file is not known. {_SUPPORTED}")
                    raise _damaged("The file is damaged: its list is not valid JSON.")
                if character == "[":
                    depth, wanted = 1, "{]"
                elif character == ",":
                    wanted = "{"
                elif character == "]":
                    depth, wanted, ended = 0, "", True
                else:
                    depth, start = 2, at
                    kept, size, marks, too_large = [], 0, 0, False
                at += 1
                continue
            match = _MARK.search(piece, at)
            if match is None:
                break
            at = match.end()
            mark = match[0]
            marks += 1
            if mark == '"':
                in_string = True
            elif mark in "{[":
                depth += 1
            elif mark in "}]":
                depth -= 1
                if depth == 1:
                    wanted = ",]"
                    fits = not too_large and size + at - start <= MAX_CHARACTERS
                    yield "".join((*kept, piece[start:at])) if fits else None
                    kept = []
            too_large = too_large or marks > MAX_MARKS or depth > MAX_DEPTH
        if depth >= 2:
            size += end - start
            too_large = too_large or size > MAX_CHARACTERS
            if too_large:
                kept = []
            else:
                kept.append(piece[start:])
    if not ended:
        raise _damaged("The file is empty or ends too early.")


def _unsupported(message: str) -> PackError:
    return PackError(PackErrorCode.EXPORT_UNSUPPORTED, message)


def _damaged(message: str) -> PackError:
    return PackError(PackErrorCode.EXPORT_DAMAGED, message)


def _too_large(message: str) -> PackError:
    return PackError(PackErrorCode.EXPORT_TOO_LARGE, message)
