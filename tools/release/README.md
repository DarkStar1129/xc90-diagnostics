# Release engineering — developer instructions

This directory and `shared_core/` are developer-only. Both application ZIPs retain the existing layouts and imports (Windows Workbench 3.14 x86, Collector 3.14 x64, offline Linux). They do not require the developer tree.

## Workflow (standard library only)

From the development root:

```sh
python tools/release/release_builder.py check
python -m unittest discover -s tools/release -v
# Edit approved shared_core/modules or shared_core/tests files, not their mirrors.
# Review any changed inventories or version constants before explicit sync.
python tools/release/release_builder.py sync
python tools/release/release_builder.py check
(cd workbench && python -u staged_tests.py --core)
(cd data-collector && python -u staged_tests.py --core)
# Use log paths outside this checkout (e.g. --log /tmp/wb-core.log).
python tools/release/run_without_tk.py
python tools/release/release_builder.py build --output dist
```

Linux GUI tests may use `xvfb-run`. `run_without_tk.py` intentionally blocks Tk imports to exercise explicit GUI-test skips, not a real missing-dependency host. No new dependencies are needed. Supported development target remains Python 3.13/3.14, not Windows 7.

## Contract

- `layout.json` is the reviewed inventory, shared-file mapping, version and protected SHA-256 pin set. All new release files require explicit inclusion. Unlisted files cause refusal unless matched by the explicit layout exclusion patterns (currently bytecode caches only). Keep private/runtime files outside the clean development checkout. This is not a content redactor: review and scan any changed allowlisted file before committing it. Existing bundled research fixtures are retained unchanged.
- `check` refuses generated-copy, shared-contract or manifest drift. `sync` explicitly regenerates only declared shared copies/contracts/manifests, writes each file atomically, and verifies afterward. It is not a multi-file transaction: if interrupted, review the diff and run `check` before building. Never edit the generated copies directly; review before overwriting intentional changes.
- Protected path pins cover 15 Workbench modules and both extra trace-index copies (17 locations). They are pinned to the 0.1.58/0.7.0 baseline. No protected edits, no transport imports/execution, no adapter or service calls. Pins and inventory are consistency controls, not cryptographic signatures or authorization to modify code.
- `build` requires clean generated files and a new output directory. Fixed timestamps, modes, order, and compression level; verifies ZIP bytes and members before publishing both archives and SHA256SUMS together. Byte reproducibility applies to the tested same Python/zlib environment; different compression library versions may differ. No overwrite of existing output. Use a trusted local checkout with no concurrent edits; path/reparse checks are best-effort and are not a sandbox for hostile concurrent filesystem mutation.
- Shared-source imports remain as before. Static import-boundary tests detect direct GUI/transport imports in analysis modules, with narrowly scoped static preflight exception; they do not prove transitive isolation. Intentionally divergent platform adapters remain distinct. Full package namespace consolidation and generalized controller extraction are separate milestones.

## Rollback

Keep the immutable previous ZIPs. Revert the development change as a unit; packages are standalone and need no new migration. Do not restore or initialize service interlock state or perform vehicle operations as part of release engineering.


### 0.1.60 / 0.7.2 release verification
Run `python tools/release/release_builder.py check`, the tooling tests, `python tools/release/release_builder.py build --output dist`, then `xvfb-run -a python tools/release/verify_build.py dist` on Linux (Linux development only). The latter verifies checksum/member/content equality against the clean source and runs both test suites outside the developer tree. Use `--discard-mirror-edits` only after reviewing and explicitly deciding to discard local mirror edits. On POSIX sync preserves existing file permissions. `run_without_tk.py --mode missing` and `--mode broken` exercise the optional Tk failure paths. No concurrent edits.

### Full acceptance versus headless compatibility

`verify_build.py --require-gui` (the default) requires zero skipped tests and sets `XC90_REQUIRE_TK=1`. Use `--headless` only for optional-Tk compatibility; it accepts only Tk-unavailable skip reasons, reports skip counts, and is not full GUI acceptance. Both archives are validated before either suite is executed. Child interpreters disable user-site imports. The verifier uses its current interpreter for both offline suites; Windows owner acceptance must separately use the x86 Workbench and x64 Collector interpreters from fresh extracted directories.

### 0.1.62.1 / 0.7.4.1 staged owner acceptance

Do not use bulk discovery or the combined verifier as the Windows owner-acceptance command. The previous Workbench GUI suite triggered two guest BSODs. Both extracted applications now include `staged_tests.py`, with identical source in `tools/release/staged_tests.py`. `--core` blocks native Tcl/Tk creation in the test interpreter, `--list-gui` lists real-widget cases, and `--gui-test ID` runs one isolated case with durable start/end logs and Windows resource observations. Existing mock-based UI checks only import Tk. Windows bulk `--all-gui` is refused; direct discovery skips real-widget cases unless explicitly opted in. On Linux `--all-gui` runs each isolated test and stops on failure. Use separate fresh logs and do not rerun after guest failure. No complete acceptance without all core and GUI tests. Keep all logs outside the release input tree, never commit private logs or crash dumps.
