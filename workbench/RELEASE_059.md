# Version 0.1.59 — shared-source release engineering candidate

2026-12-11. Based on Windows regression-accepted Workbench 0.1.58 / Collector 0.7.0 (both logs OK, exit code 0). No stable release or hardware validation. Review and design PR #12 remains draft. GitHub main remains 0.1.57 / 0.6.9.

## Changes
- Development-only canonical shared tree: 22 files (17 modules and 5 test files) copied verbatim from previous applications, with original runtime import locations maintained by a standard-library release builder. Three intentionally divergent modules remain separate. No new runtime dependency or cross-application import requirement.
- Developer tool `tools/release/release_builder.py` (in the separate source development kit) verifies the explicit release inventory and protected SHA-256 pins, rejects generated-copy drift, provides explicit sync, and produces deterministic archives with SHA-256 manifests and a checksum list. Only reviewed files enter the archives; unknown/unlisted paths are excluded. Fixed metadata and compression; same Python/zlib reproducibility, not guaranteed across compression implementations.
- Workbench GUI-specific regression tests import Tk only when required; missing tkinter or _tkinter produces an explicit skip for that test, without suppressing unrelated errors or non-GUI tests.
- Runtime changes limited to version strings. Protected service/transport and shared analysis source bytes match 0.1.58/0.7.0. No diagnostic behavior changes, new service routes, vehicle operations, registry modifications, firmware updates, x86 worker, host journal or dependency migration.

## Offline validation
- Linux Python 3.13.5, Tk 8.6/Xvfb: Workbench 582/582 (27.928 s, exit 0); Collector 216/216 (6.060 s, exit 0).
- Simulated missing Tk imports: Workbench 582 discovered, 571 passed, 11 skipped, zero errors/failures, exit 0 (27.925 s). Actual Tk-free host remains unverified.
- Developer-only release tooling: 12/12 (2.833 s, exit 0), including deterministic ZIPs, explicit sync/drift, protected pins, no unlisted/private files copied, invalid path/duplicate JSON rejection and direct-import boundary check.
- All 22 shared files unchanged and 17 protected locations verified; 240 Python paths parsed with transitional 3.8 grammar (not a Windows 7 support claim).

## Remaining acceptance
Windows x86/x64 offline regression with exit codes, manual Windows launcher and GUI checks, real archive memory benchmark, independent review of 0.1.58/0.7.0 plus this release, GitHub synchronization. X-02 full registry consolidation deferred because protected j2534.py is excluded; W-01/W-06 remain open and service gates unchanged. No additional vehicle connection is required. Next: shared design tokens, fonts/accessibility and theme consistency; controllers before shell migration. See development kit README.
