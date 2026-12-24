"""Ask a PDF a question through the MCP server, as an AI client would, but without a model.

python packages/mcp/examples/ask_pdf.py paper.pdf "What was the sample size?" [token budget]
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.types import CallToolResult, TextContent


def text(result: CallToolResult) -> str:
    return "\n".join(item.text for item in result.content if isinstance(item, TextContent))


async def main(pdf: Path, question: str, budget: int) -> int:
    home = os.environ.get("TOKENLESS_HOME")
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "tokenless_mcp", "--allow", str(pdf.parent)],
        env={"TOKENLESS_HOME": home} if home else None,  # not passed on otherwise
    )
    async with Client(server) as client:
        document = await client.call_tool("ingest_document", {"path": str(pdf)})
        if document.is_error or document.structured_content is None:
            sys.stderr.write(text(document) + "\n")
            return 1
        arguments = {
            "document_id": document.structured_content["document_id"],
            "question": question,
            "token_budget": budget,
        }
        answer = await client.call_tool("retrieve_context", arguments)
        sys.stdout.write(text(answer) + "\n")
        return int(bool(answer.is_error))


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)
    tokens = int(sys.argv[3]) if len(sys.argv) == 4 else 2000
    raise SystemExit(asyncio.run(main(Path(sys.argv[1]).resolve(), sys.argv[2], tokens)))
