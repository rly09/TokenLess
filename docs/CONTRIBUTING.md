# Contributing

## 1. Before contributing

Read `AGENTS.md` and the relevant architecture/specification documents.

## 2. Branching

Use focused branches:
- `feat/...`
- `fix/...`
- `docs/...`
- `test/...`
- `refactor/...`

## 3. Commits

Prefer clear conventional commit messages:
- `feat(core): add page-aware extraction`
- `fix(parser): preserve rotated page text`
- `test(retrieval): add token-budget regression cases`
- `docs(mcp): clarify tool permissions`

## 4. Pull request checklist

- [ ] Scope is focused.
- [ ] Tests added or updated.
- [ ] Formatting and lint checks pass.
- [ ] Privacy implications reviewed.
- [ ] Source provenance preserved.
- [ ] No unverified token-saving claims.
- [ ] Documentation updated.
- [ ] Dependencies and licenses reviewed.
- [ ] Failure and fallback behavior tested.

## 5. Reporting benchmarks

Include machine, document fixture IDs, parser/model versions, tokenizer identifier, baseline and optimized counts, and quality results.

## 6. Reporting security issues

Do not publish exploitable details before maintainers have had a reasonable opportunity to investigate and release a fix. Provide reproduction steps without sharing private user documents.
