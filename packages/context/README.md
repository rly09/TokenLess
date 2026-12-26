# tokenless-context

Portable context packs for `tokenless-core`: the goal, requirements, decisions, code and quoted evidence of a task in one checked JSON file, to
continue it in another AI tool. Everything runs on this computer, without a network, an API key or an AI model.

```bash
tokenless pack create --title "Contract review" --goal "Find the risks" --pdf contract.pdf --question "What is the notice period?"
tokenless pack render ID --budget 2000          # text to paste into any AI tool
tokenless pack export ID --out review.tokenless.json
```

Conversations from the official exports of ChatGPT and Claude can be searched and quoted in a pack. **Real exports of both: not yet validated**
([docs/CONVERSATIONS.md](https://github.com/rly09/TokenLess/blob/main/docs/CONVERSATIONS.md)):

```bash
tokenless chats import export.zip
tokenless chats search "why did we choose SQLite"
tokenless chats pack 3fa1b2c4:11-12 --save
```

Format, commands and limits: [docs/CONTEXT_PACKS.md](https://github.com/rly09/TokenLess/blob/main/docs/CONTEXT_PACKS.md).
