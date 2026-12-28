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
- [x] A license for TokenLess itself is chosen: MIT (ADR-036).
- [ ] Each package has a copy of `LICENSE` and names it in `license-files`.
- [ ] `scripts/build_notices.py` rerun for the shipped versions, and the difference reviewed. It covers what each package installs. A test fails if something is missing.
- [ ] License review and notices for the numpy wheels (extra `semantic`). They bundle libraries that differ by platform. Also for the embedding models, if they are shipped: bge-small-en-v1.5 (MIT), all-MiniLM-L6-v2 (Apache-2.0).
- [ ] If an installer bundles the dependencies: notices of colorama, pywin32 and pywebview added, which differ by platform. certifi is MPL-2.0, so its source must be offered.
- [ ] The terms of the tokenizer vocabulary checked. Its publisher states no license for the file. TokenLess does not distribute it: the user downloads it.
- [ ] FreeType and Independent JPEG Group credits appear in the product documentation.
- [ ] PyMuPDF is absent from every package, installer and image (`scripts/smoke_test.py`).
- [ ] A lawyer has reviewed the notices and the development-only use of PyMuPDF.

## Integration
- [ ] Host capabilities verified against current official docs.
- [ ] Compatibility matrix updated.
- [ ] Upload interception claims match tested behavior.
- [x] Browser extension, signed in, on the real ChatGPT and Claude: inserts into a new chat on both, and leaves open settings unchanged on Claude (seen on 2026-12-26). Settings of ChatGPT: **not tested, accepted by the owner.** See `IMPLEMENTATION_ASSESSMENT.md`, section 14.
- [ ] Fallback tested.
- [ ] No duplicate upload/context behavior.
- [ ] User can disable integration.

## Documentation and claims
- [ ] Setup instructions tested on a clean machine. `scripts/clean_install_test.py` does it in CI.
- [ ] The classifier `Private :: Do Not Upload` removed from the packages to publish, after approval.
- [ ] Limitations documented, including that no 10-K filing was tested.
- [ ] Every platform named as supported has passed CI (`PLATFORM_SUPPORT.md`).
- [ ] Token savings claims supported by reproducible results.
- [ ] Supported OS/browser/host versions listed.
- [ ] Privacy notice reviewed.
