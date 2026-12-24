# Release Checklist

## Product correctness
- [ ] Core tests pass.
- [ ] Golden PDF suite passes.
- [ ] Page provenance is preserved.
- [ ] Low-confidence behavior retains content.
- [ ] Original documents remain unchanged.
- [ ] Token measurements are labelled correctly.
- [ ] Quality benchmark is completed.

## Privacy and security
- [ ] Local-only mode verified with network monitoring.
- [ ] No document content in logs.
- [ ] Local API authentication enabled.
- [ ] Allowed-path policy tested.
- [ ] Parser limits configured, and `tests/unit/test_isolation.py` passed on every supported platform.
- [ ] Deletion behavior verified.
- [ ] Dependencies reviewed.

## Licenses
- [ ] A license for TokenLess itself is chosen.
- [ ] `scripts/build_notices.py` rerun for the shipped versions, and the difference reviewed.
- [ ] License review and notices for the numpy wheels (extra `semantic`). They bundle libraries that differ by platform. Also for the embedding models, if they are shipped: bge-small-en-v1.5 (MIT), all-MiniLM-L6-v2 (Apache-2.0).
- [ ] Notices added for the MCP SDK and its dependencies, if `tokenless-mcp` is shipped. All are permissive (ADR-022).
- [ ] Notices added for Starlette, uvicorn, pywebview and their dependencies, if the desktop application is shipped. All are permissive (ADR-023).
- [ ] Notices added for tiktoken and its dependencies (regex, requests, certifi, urllib3, idna, charset-normalizer). certifi is MPL-2.0.
- [ ] FreeType and Independent JPEG Group credits appear in the product documentation.
- [ ] PyMuPDF is absent from every package, installer and image (`scripts/smoke_test.py`).
- [ ] A lawyer has reviewed the notices and the development-only use of PyMuPDF.

## Integration
- [ ] Host capabilities verified against current official docs.
- [ ] Compatibility matrix updated.
- [ ] Upload interception claims match tested behavior.
- [ ] Fallback tested.
- [ ] No duplicate upload/context behavior.
- [ ] User can disable integration.

## Documentation and claims
- [ ] Setup instructions tested on a clean machine.
- [ ] Limitations documented, including that no 10-K filing was tested.
- [ ] Every platform named as supported has passed CI (`PLATFORM_SUPPORT.md`).
- [ ] Token savings claims supported by reproducible results.
- [ ] Supported OS/browser/host versions listed.
- [ ] Privacy notice reviewed.
