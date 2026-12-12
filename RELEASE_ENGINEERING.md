# XC90 Workbench 0.1.59 / Collector 0.7.1 — development kit

This source snapshot contains the complete standalone application trees plus the authoritative shared research source and release tooling. It is based on Workbench 0.1.58 / Collector 0.7.0, which passed the owner's Windows regression runs with exit codes 0. Main on GitHub is still 0.1.57 / 0.6.9; apply/import the intervening candidate before applying this incremental patch. Do not replace the repository's consolidated `docs/agents/HANDOFF.md` with this kit's notes. Follow the existing repository `AGENTS.md` restrictions when working in GitHub.

## Structure

- `shared_core/modules/`, `shared_core/tests/`: authoritative shared files. Keep protected sources unchanged.
- `workbench/`: independent application layout (generated shared compatibility copies under original paths).
- `data-collector/`: independent Collector layout (generated shared copies at the original paths).
- `tools/release/`: standard-library builder, inventory, developer tests, simulated missing-Tk runner and detailed instructions.

Read `tools/release/README.md` first. Start with `python tools/release/release_builder.py check`. The release builder is development-only: users can extract and run either application ZIP without this kit. The design is intentionally an incremental release engineering change, not a runtime namespace migration or a completed GUI redesign.

## Security and privacy boundaries

No new vehicle operations, no protected service/transport edits, no x86 worker, journal, registry modification or PySide6 migration. Existing W-01/W-06 and all live restrictions remain. Only approved source and historical bundled fixtures already present in the previous release archives are in this kit; no newly supplied private capture files or reports are included. The tool is not a privacy scanner. Review any future allowlist additions or modified files before publishing. No hardware validation or stable release is claimed.


### 0.1.60 / 0.7.2 release verification
Run `python tools/release/release_builder.py check`, the tooling tests, `python tools/release/release_builder.py build --output dist`, then `xvfb-run -a python tools/release/verify_build.py dist` on Linux (Linux development only). The latter verifies checksum/member/content equality against the clean source and runs both test suites outside the developer tree. Use `--discard-mirror-edits` only after reviewing and explicitly deciding to discard local mirror edits. On POSIX sync preserves existing file permissions. `run_without_tk.py --mode missing` and `--mode broken` exercise the optional Tk failure paths. No concurrent edits.

### 0.1.62.1 / 0.7.4.1 reliability hotfix

This kit follows the 0.1.62 / 0.7.4 sidebar kit, not main or PR #19 directly. Do not apply its incremental patch to an older baseline. Read RELEASE_0621.md and RELEASE_0741.md. Use staged tests, not bulk graphical regression, on Windows. No new vehicle operations; retain all gates and protected hashes. Windows acceptance remains pending. The new shared test-only modules are included in the generated 28-file shared contract.
