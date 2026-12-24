# tokenless-mcp

A local MCP server for `tokenless-core`. AI clients get passages from your PDFs, with page numbers and within a token budget. It speaks stdio,
opens no port, calls no AI model and sends nothing over the network. The client sends the passages to the model that you use there.

```bash
tokenless setup                                      # optional: tokenizer and search model
tokenless-mcp --check --allow /path/to/papers        # shows the settings
```

Give your client the command `/full/path/to/tokenless-mcp --allow /path/to/papers`. Only PDFs in that folder can be read. `tokenless doctor`
shows the full path. The extra `semantic` adds search by meaning.

Clients, tools and limits: [docs/MCP_SERVER.md](https://github.com/rly09/TokenLess/blob/main/docs/MCP_SERVER.md).
