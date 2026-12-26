"""Install the built wheels in an empty environment and use them as a new user would.

    python scripts/clean_install_test.py dist [--model] [--desktop]

It works in a temporary folder with its own virtual environment, and removes every variable that
could lead back to this repository. The PDF is a copy. It needs the network: pip gets the
dependencies, and `tokenless setup` the tokenizer. With --model also the search model (134 MB).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PDF = REPO_ROOT / "tests" / "fixtures" / "phase0" / "clean_report.pdf"
QUESTION = "What does the report say about costs?"
_CLIENT = """
import asyncio, sys
from mcp import Client, StdioServerParameters

async def main(server, pdf, folder, data, outside):
    args = ["--allow", folder, "--data-dir", data, "--packs", "default"]
    options = StdioServerParameters(command=server, args=args)
    async with Client(options) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
        assert {"ingest_document", "search_document", "retrieve_context"} <= tools, tools
        refused = await client.call_tool("ingest_document", {"path": outside})
        assert refused.is_error and "PATH_NOT_ALLOWED" in refused.content[0].text
        made = await client.call_tool("ingest_document", {"path": pdf})
        assert not made.is_error, made.content
        key = made.structured_content["document_id"]
        question = {"document_id": key, "question": sys.argv[6], "token_budget": 1500}
        reply = await client.call_tool("retrieve_context", question)
        assert not reply.is_error, reply.content
        assert "[p. " in reply.content[0].text, reply.content[0].text
        packs = (await client.call_tool("list_contexts", {})).structured_content["packs"]
        loaded = await client.call_tool("load_context", {"pack_id": packs[0]["pack_id"]})
        assert not loaded.is_error and "Never round" in loaded.content[0].text, loaded.content
        print("search:", "hybrid" if "search hybrid" in reply.content[0].text else "bm25")

if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:6]))
"""


class Computer:
    """An environment without a trace of the repository."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.data = folder / "data"
        self.bin = folder / "venv" / ("Scripts" if os.name == "nt" else "bin")
        venv.create(folder / "venv", with_pip=True)
        hidden = ("PYTHON", "TOKENLESS", "TIKTOKEN", "VIRTUAL_ENV")
        kept = {name: value for name, value in os.environ.items() if not name.startswith(hidden)}
        self.environment = {**kept, "TOKENLESS_HOME": str(self.data)}

    def program(self, name: str) -> str:
        found = shutil.which(name, path=str(self.bin))
        if found is None:
            raise SystemExit(f"The command {name} is not installed")
        return found

    def run(self, name: str, *arguments: str, expected: int = 0) -> str:
        done = subprocess.run(  # noqa: S603 - our own programs
            [self.program(name), *arguments],
            capture_output=True,
            check=False,
            cwd=self.folder,
            encoding="utf-8",
            env=self.environment,
            stdin=subprocess.DEVNULL,
            timeout=600,
        )
        if done.returncode != expected:
            raise SystemExit(
                f"{name} {arguments[0]}: exit code {done.returncode}, expected {expected}\n"
                f"{done.stdout}\n{done.stderr}"
            )
        return done.stdout + done.stderr


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {message}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path, help="folder with the wheels")
    parser.add_argument("--model", action="store_true", help="also install and use the model")
    parser.add_argument("--desktop", action="store_true", help="also install the application")
    options = parser.parse_args()
    # Windows keeps files of an ended process open for a moment.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        use(Computer(Path(folder).resolve()), options)


def use_browser(computer: Computer) -> None:
    """The registration for the extension, in a home folder of its own."""
    if sys.platform != "darwin":
        computer.run("tokenless", "browser", "status", expected=1)
        return
    before = computer.environment
    home = computer.folder / "home"
    home.mkdir()
    computer.environment = {**before, "HOME": str(home)}
    computer.run("tokenless", "browser", "install")  # starts the registered program once
    computer.run("tokenless", "browser", "status")
    computer.run("tokenless", "browser", "uninstall")
    check(not list(home.rglob("*.json")), "a registration was left behind")
    computer.environment = before
    print("Browser connection: OK")


def use(computer: Computer, options: argparse.Namespace) -> None:
    install_wheels(computer, options)
    papers = computer.folder / "papers"
    papers.mkdir()
    pdf = Path(shutil.copy(PDF, papers / "report.pdf"))
    before = hashlib.sha256(pdf.read_bytes()).hexdigest()
    use_setup(computer, pdf, options)
    use_commands(computer, pdf, options)
    use_packs(computer, pdf)
    use_chats(computer)
    use_browser(computer)
    use_mcp(computer, pdf, options)
    check(hashlib.sha256(pdf.read_bytes()).hexdigest() == before, "the PDF was changed")
    if options.desktop:
        # The other script finds the program through PATH, so this makes it use the installed one.
        path = f"{computer.bin}{os.pathsep}{computer.environment['PATH']}"
        computer.environment["PATH"] = path
        smoke = REPO_ROOT / "scripts" / "smoke_test_desktop.py"
        print(computer.run("python", str(smoke)).strip())
    print(f"OK: Python {sys.version.split()[0]} on {sys.platform}")


def install_wheels(computer: Computer, options: argparse.Namespace) -> None:
    extra = "[semantic]" if options.model else ""
    wanted = [f"tokenless-mcp{extra}", *(["tokenless-desktop"] if options.desktop else [])]
    install = ("-m", "pip", "install", "--quiet", "--disable-pip-version-check")
    links = f"--find-links={options.dist.resolve()}"
    computer.run("python", *install, "--only-binary=:all:", links, *wanted)
    computer.run("python", "-m", "pip", "check")
    where = computer.run("python", "-c", "import tokenless_core as t; print(t.__file__)")
    check(Path(where.strip()).resolve().is_relative_to(computer.folder), f"imported from {where}")
    installed = computer.run("python", "-m", "pip", "list", "--format=freeze").lower()
    check("pymupdf" not in installed, "PyMuPDF must not be installed (ADR-008)")
    print("Installed:", computer.run("tokenless", "--version").strip())


def use_setup(computer: Computer, pdf: Path, options: argparse.Namespace) -> None:
    # Before: a clear message, and estimates work.
    computer.run("tokenless", "doctor")
    refused = computer.run("tokenless", "ask", str(pdf), QUESTION, expected=1)
    check("tokenless setup --tokenizer o200k_base" in refused, refused)
    check("[p. " in computer.run("tokenless", "ask", str(pdf), QUESTION, "--estimate"), "estimate")
    model = "bge-small-en-v1.5" if options.model else "none"
    setup = ("setup", "--embedding-model", model)
    check("Nothing was" in computer.run("tokenless", *setup, expected=1), "setup without a yes")

    computer.run("tokenless", *setup, "--yes")
    check("already installed" in computer.run("tokenless", *setup), "a second setup")
    found = json.loads(computer.run("tokenless", "doctor", "--json"))
    levels = {item["name"]: item["level"] for item in found["checks"]}
    names = ("PDF reading", "Tokenizer", "MCP server", *(["Search model"] if options.model else []))
    check(all(levels[name] == "ok" for name in names), str(found))
    print("Setup and doctor: OK")


def use_commands(computer: Computer, pdf: Path, options: argparse.Namespace) -> None:
    result = json.loads(computer.run("tokenless", "ask", str(pdf), QUESTION, "--json"))
    check(bool(result["pages"]) and "[p. " in result["context"], "no page citation")
    if options.model:
        hybrid = computer.run("tokenless", "ask", str(pdf), QUESTION, "--method", "hybrid")
        check("(hybrid)" in hybrid, "hybrid search")
    out, report = computer.folder / "report.md", computer.folder / "report.json"
    outputs = ("--out", str(out), "--report", str(report))
    computer.run("tokenless", "optimize", str(pdf), *outputs)
    check("<!-- p1 -->" in out.read_text(encoding="utf-8"), "no page marks")
    tokens = json.loads(report.read_text(encoding="utf-8"))["tokens"]
    check("o200k_base" in tokens["tokenizer_id"], str(tokens))
    computer.run("tokenless", "optimize", str(pdf), "--out", str(pdf), "--force", expected=1)
    print("Questions and optimize: OK")


def use_packs(computer: Computer, pdf: Path) -> None:
    """Create a pack, carry it to another data folder as a file, and use it there."""
    statements = ("--goal", "Review the report", "--requirement", "Never round a number")
    evidence = ("--pdf", str(pdf), "--question", QUESTION)
    made = computer.run("tokenless", "pack", "create", "--title", "Review", *statements, *evidence)
    pack = made.split("Created ")[1].split()[0]
    file, other = computer.folder / "review.tokenless.json", str(computer.folder / "other")
    computer.run("tokenless", "pack", "export", pack, "--out", str(file))
    computer.run("tokenless", "pack", "export", pack, "--out", str(file), expected=1)
    computer.run("tokenless", "pack", "import", str(file), "--data-dir", other)
    verified = computer.run("tokenless", "pack", "verify", str(file), "--pdf", str(pdf))
    check("NOT FOUND" not in verified and "quotes found" in verified, verified)
    text = computer.run("tokenless", "pack", "render", pack, "--data-dir", other)
    check("Never round a number" in text and "report.pdf, p. " in text, text)
    file.write_text(file.read_text(encoding="utf-8").replace("Never", "Always"), encoding="utf-8")
    computer.run("tokenless", "pack", "verify", str(file), expected=1)
    print("Context packs: OK")


def use_chats(computer: Computer) -> None:
    """Import an export twice, find a message, take it into a pack, and delete everything."""
    message = {"uuid": "m1", "sender": "human", "text": "The meeting moves to Friday."}
    export = computer.folder / "conversations.json"
    export.write_text(json.dumps([{"uuid": "c1", "name": "Plans", "chat_messages": [message]}]))
    computer.run("tokenless", "chats", "import", str(export))
    check("1 unchanged" in computer.run("tokenless", "chats", "import", str(export)), "duplicate")
    found = json.loads(computer.run("tokenless", "chats", "search", "meetings", "--json"))
    reference = found["messages"][0]["reference"]
    saved = computer.run("tokenless", "chats", "pack", reference, "--space", "chats", "--save")
    check("The meeting moves to Friday." in saved and "Saved " in saved, saved)
    computer.run("tokenless", "chats", "delete", "--all")
    computer.run("tokenless", "chats", "search", "meetings", expected=3)
    print("Conversations: OK")


def use_mcp(computer: Computer, pdf: Path, options: argparse.Namespace) -> None:
    client = computer.folder / "client.py"
    client.write_text(_CLIENT, encoding="utf-8")
    outside = shutil.copy(PDF, computer.folder / "outside.pdf")
    places = (str(pdf), str(pdf.parent), str(computer.data), str(outside))
    server = computer.program("tokenless-mcp")
    reply = computer.run("python", str(client), server, *places, QUESTION)
    check(("hybrid" if options.model else "bm25") in reply, reply)
    print("MCP client:", reply.strip())


if __name__ == "__main__":
    main()
